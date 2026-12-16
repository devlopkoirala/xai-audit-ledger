#!/usr/bin/env python3


import json
import logging
import os
import time
from typing import Any, Dict, List

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ipv4, ether_types
from ryu.app.wsgi import ControllerBase, WSGIApplication, route
from webob import Response

logger = logging.getLogger("ryu.app.xai_audit")

# Network Policy Configuration

WHITELISTED_IPS = set(
    os.getenv("WHITELISTED_IPS", "10.0.0.1,10.0.0.2").split(",")
)

ML_API_IP        = os.getenv("ML_API_IP", "10.0.0.3")
ML_API_PORT      = int(os.getenv("ML_API_PORT", "8000"))
IPFS_IP          = os.getenv("IPFS_IP", "10.0.0.4")
IPFS_WRITE_PORT  = int(os.getenv("IPFS_WRITE_PORT", "5001"))
BLOCKCHAIN_IP    = os.getenv("BLOCKCHAIN_IP", "10.0.0.5")
BLOCKCHAIN_PORT  = int(os.getenv("BLOCKCHAIN_PORT", "8545"))
RATE_LIMIT_PPS   = int(os.getenv("RATE_LIMIT_PPS", "10"))

FRAUD_QUARANTINE_THRESHOLD = float(os.getenv("FRAUD_QUARANTINE_THRESHOLD", "0.9"))

# Flow table priority levels (higher = matched first)
PRIORITY_DYNAMIC  = 200   # Dynamic audit-state-driven rules (highest)
PRIORITY_HIGH     = 100   # Static whitelist/block rules
PRIORITY_MEDIUM   = 50    # Static allow rules (backend → IPFS, rate-limited blockchain)
PRIORITY_LOW      = 10    # L2 learning-switch fallback
PRIORITY_DEFAULT  = 1     # Table-miss → send to controller

APP_NAME = "xai_audit_controller"
METER_ID_RATELIMIT = 1




class XAIAuditController(app_manager.RyuApp):
    """
    OpenFlow 1.3 SDN controller implementing static + dynamic enforcement
    for the XAI Audit Ledger pipeline.

    Dynamic behaviour: OpenFlow DROP rules are installed at the switch data
    plane in real time when the backend reports an integrity failure or a
    high fraud risk score.
    """

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]
    _CONTEXTS = {"wsgi": WSGIApplication}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mac_to_port: Dict[int, Dict[str, int]] = {}
        self.datapaths: Dict[int, Any] = {}

        # Dynamic enforcement state
        self.blocked_hosts: Dict[str, Dict[str, Any]] = {}

        # Track whether static rules are installed (for differential testing)
        self.static_rules_installed = False

        # Register REST controller
        wsgi = kwargs["wsgi"]
        wsgi.register(PolicyRESTController, {APP_NAME: self})

        logger.info("XAI Audit Controller started")
        logger.info("  Whitelisted IPs: %s", WHITELISTED_IPS)
        logger.info("  ML API: %s:%d", ML_API_IP, ML_API_PORT)
        logger.info("  IPFS: %s:%d", IPFS_IP, IPFS_WRITE_PORT)
        logger.info("  Blockchain: %s:%d", BLOCKCHAIN_IP, BLOCKCHAIN_PORT)
        logger.info("  Rate limit: %d pps", RATE_LIMIT_PPS)
        logger.info("  Quarantine threshold: %.2f", FRAUD_QUARANTINE_THRESHOLD)

    # Switch Connection Handler

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        """When a switch connects, install table-miss and all static policies."""
        datapath = ev.msg.datapath
        dpid = datapath.id
        self.datapaths[dpid] = datapath
        logger.info("Switch connected: dpid=%016x", dpid)

        # Table-miss: forward to controller for L2 learning
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        match = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER,
                                          ofproto.OFPCML_NO_BUFFER)]
        self._add_flow(datapath, PRIORITY_DEFAULT, match, actions)

        # Install static security policies
        self._install_all_static_rules(datapath)
        self.static_rules_installed = True

    # Static Rule Installation

    def _install_all_static_rules(self, datapath):
        """Install all 3 static security policies on a switch."""
        self._install_whitelist_rule(datapath)
        self._install_ipfs_block_rule(datapath)
        self._install_rate_limit_rule(datapath)

    def _install_whitelist_rule(self, datapath):
        """
        Rule 1 — ML API Whitelist:
        ALLOW whitelisted IPs to reach ML_API_IP:ML_API_PORT (priority HIGH).
        DROP all other sources to ML_API_IP:ML_API_PORT (priority MEDIUM).
        """
        parser = datapath.ofproto_parser
        ofproto = datapath.ofproto

        # ALLOW each whitelisted IP
        for src_ip in WHITELISTED_IPS:
            match = parser.OFPMatch(
                eth_type=ether_types.ETH_TYPE_IP,
                ipv4_src=src_ip,
                ipv4_dst=ML_API_IP,
                ip_proto=6,  # TCP
                tcp_dst=ML_API_PORT,
            )
            actions = [parser.OFPActionOutput(ofproto.OFPP_NORMAL)]
            self._add_flow(datapath, PRIORITY_HIGH, match, actions)
            logger.info("  Rule1 ALLOW: %s → %s:%d", src_ip, ML_API_IP, ML_API_PORT)

        # DROP all other sources → ML API (lower priority catches non-whitelisted)
        match_drop = parser.OFPMatch(
            eth_type=ether_types.ETH_TYPE_IP,
            ipv4_dst=ML_API_IP,
            ip_proto=6,
            tcp_dst=ML_API_PORT,
        )
        self._add_flow(datapath, PRIORITY_MEDIUM, match_drop, [])  # empty actions = DROP
        logger.info("  Rule1 DROP: * → %s:%d (non-whitelisted)", ML_API_IP, ML_API_PORT)

    def _install_ipfs_block_rule(self, datapath):
        """
        Rule 2 — IPFS Direct Write Block:
        ALLOW ML_API_IP → IPFS_IP (any port) at priority HIGH.
        DROP  * → IPFS_IP:IPFS_WRITE_PORT at priority MEDIUM.

        Only the authorised backend pipeline can write to IPFS.
        Any host attempting a direct IPFS write is blocked at the switch.
        """
        parser = datapath.ofproto_parser
        ofproto = datapath.ofproto

        # ALLOW backend → IPFS (all TCP, because it needs read+write)
        match_allow = parser.OFPMatch(
            eth_type=ether_types.ETH_TYPE_IP,
            ipv4_src=ML_API_IP,
            ipv4_dst=IPFS_IP,
            ip_proto=6,
        )
        actions = [parser.OFPActionOutput(ofproto.OFPP_NORMAL)]
        self._add_flow(datapath, PRIORITY_HIGH, match_allow, actions)
        logger.info("  Rule2 ALLOW: %s → %s (authorised)", ML_API_IP, IPFS_IP)

        # DROP all others → IPFS write port
        match_drop = parser.OFPMatch(
            eth_type=ether_types.ETH_TYPE_IP,
            ipv4_dst=IPFS_IP,
            ip_proto=6,
            tcp_dst=IPFS_WRITE_PORT,
        )
        self._add_flow(datapath, PRIORITY_MEDIUM, match_drop, [])  # DROP
        logger.info("  Rule2 DROP: * → %s:%d (unauthorised)", IPFS_IP, IPFS_WRITE_PORT)

    def _install_rate_limit_rule(self, datapath):
        """
        Rule 3 — Blockchain Query Rate Limit:
        Install an OpenFlow meter that drops excess packets to
        BLOCKCHAIN_IP:BLOCKCHAIN_PORT above RATE_LIMIT_PPS packets/sec.
        """
        parser = datapath.ofproto_parser
        ofproto = datapath.ofproto

        # Create meter: drop packets exceeding RATE_LIMIT_PPS
        bands = [
            parser.OFPMeterBandDrop(
                type_=ofproto.OFPMBT_DROP,
                rate=RATE_LIMIT_PPS,
                burst_size=RATE_LIMIT_PPS * 2,
            )
        ]
        meter_mod = parser.OFPMeterMod(
            datapath=datapath,
            command=ofproto.OFPMC_ADD,
            flags=ofproto.OFPMF_PKTPS,
            meter_id=METER_ID_RATELIMIT,
            bands=bands,
        )
        datapath.send_msg(meter_mod)
        logger.info("  Rule3 Meter %d: %d pps drop-band", METER_ID_RATELIMIT, RATE_LIMIT_PPS)

        # Apply meter to all TCP traffic destined to blockchain node
        match = parser.OFPMatch(
            eth_type=ether_types.ETH_TYPE_IP,
            ipv4_dst=BLOCKCHAIN_IP,
            ip_proto=6,
            tcp_dst=BLOCKCHAIN_PORT,
        )
        inst = [
            parser.OFPInstructionMeter(METER_ID_RATELIMIT),
            parser.OFPInstructionActions(
                ofproto.OFPIT_APPLY_ACTIONS,
                [parser.OFPActionOutput(ofproto.OFPP_NORMAL)],
            ),
        ]
        self._add_flow(datapath, PRIORITY_MEDIUM, match, instructions=inst)
        logger.info("  Rule3 RATE-LIMIT: * → %s:%d @ %d pps",
                    BLOCKCHAIN_IP, BLOCKCHAIN_PORT, RATE_LIMIT_PPS)

    # Dynamic Policy: Block/Quarantine Host

    def block_host(self, host_ip: str, inference_id: str = "",
                   reason: str = "integrity_failure") -> Dict[str, Any]:
        """
        Install OpenFlow DROP rule for ALL traffic from host_ip on ALL switches.

        Priority DYNAMIC (200) > all static rules — guarantees the block
        takes effect regardless of other installed flows.

        Called when:
          - verifyIntegrity() returns False (explanation tampered)
          - fraud_score >= FRAUD_QUARANTINE_THRESHOLD

        Returns dict with enforcement result for API response.
        """
        if not self.datapaths:
            logger.warning("block_host: no switches connected")
            return {"status": "no_switches", "host_ip": host_ip}

        self.blocked_hosts[host_ip] = {
            "reason": reason,
            "inference_id": inference_id,
            "timestamp": time.time(),
            "switches_enforced": [],
        }

        for dpid, datapath in self.datapaths.items():
            parser = datapath.ofproto_parser
            match = parser.OFPMatch(
                eth_type=ether_types.ETH_TYPE_IP,
                ipv4_src=host_ip,
            )
            # Empty actions list = DROP at data plane
            self._add_flow(datapath, PRIORITY_DYNAMIC, match, [])
            self.blocked_hosts[host_ip]["switches_enforced"].append(dpid)
            logger.warning(
                "DYNAMIC BLOCK: host=%s dpid=%016x reason=%s inf_id=%s",
                host_ip, dpid, reason, inference_id,
            )

        return {
            "status": "blocked",
            "host_ip": host_ip,
            "reason": reason,
            "inference_id": inference_id,
            "switches": len(self.datapaths),
            "timestamp": time.time(),
        }

    def quarantine_host(self, host_ip: str, fraud_score: float,
                        inference_id: str = "") -> Dict[str, Any]:
        """
        Quarantine = block with fraud-score reason. Driven by AI risk output.
        """
        if fraud_score < FRAUD_QUARANTINE_THRESHOLD:
            return {
                "status": "below_threshold",
                "host_ip": host_ip,
                "fraud_score": fraud_score,
                "threshold": FRAUD_QUARANTINE_THRESHOLD,
            }
        logger.warning(
            "QUARANTINE: host=%s fraud_score=%.4f inference_id=%s",
            host_ip, fraud_score, inference_id,
        )
        return self.block_host(
            host_ip=host_ip,
            inference_id=inference_id,
            reason=f"quarantine:fraud_score={fraud_score:.4f}",
        )

    def unblock_host(self, host_ip: str) -> Dict[str, Any]:
        """Remove dynamic block for host_ip from all switches via OFPFC_DELETE_STRICT."""
        if host_ip not in self.blocked_hosts:
            return {"status": "not_blocked", "host_ip": host_ip}

        for dpid, datapath in self.datapaths.items():
            parser = datapath.ofproto_parser
            ofproto = datapath.ofproto
            match = parser.OFPMatch(
                eth_type=ether_types.ETH_TYPE_IP,
                ipv4_src=host_ip,
            )
            # Use DELETE_STRICT to only remove the exact flow at priority 200
            # with this exact match. This avoids accidentally deleting whitelist
            # rules that also match on ipv4_src but have additional fields.
            mod = parser.OFPFlowMod(
                datapath=datapath,
                command=ofproto.OFPFC_DELETE_STRICT,
                out_port=ofproto.OFPP_ANY,
                out_group=ofproto.OFPG_ANY,
                priority=PRIORITY_DYNAMIC,
                match=match,
            )
            datapath.send_msg(mod)
            logger.info("UNBLOCK: host=%s dpid=%016x", host_ip, dpid)

        del self.blocked_hosts[host_ip]
        return {"status": "cleared", "host_ip": host_ip}

    # Differential Testing Support

    def remove_static_rules(self) -> Dict[str, Any]:
        """
        Remove ALL static security rules from all switches.

        This is used for the Phase 6 differential test:
          1. Run pcap scenario with rules → attacker blocked
          2. Call DELETE /policy/static_rules
          3. Re-run same scenario → attacker gets through
          4. This proves enforcement is at SDN data plane, not app layer

        Only removes priorities HIGH and MEDIUM (leaves DEFAULT and LOW intact
        for basic connectivity / table-miss).
        """
        removed = 0
        for dpid, datapath in self.datapaths.items():
            parser = datapath.ofproto_parser
            ofproto = datapath.ofproto

            for priority in [PRIORITY_HIGH, PRIORITY_MEDIUM]:
                mod = parser.OFPFlowMod(
                    datapath=datapath,
                    command=ofproto.OFPFC_DELETE,
                    out_port=ofproto.OFPP_ANY,
                    out_group=ofproto.OFPG_ANY,
                    priority=priority,
                    match=parser.OFPMatch(),
                )
                datapath.send_msg(mod)
                removed += 1

            # Also delete meter
            meter_del = parser.OFPMeterMod(
                datapath=datapath,
                command=ofproto.OFPMC_DELETE,
                meter_id=METER_ID_RATELIMIT,
            )
            datapath.send_msg(meter_del)

        self.static_rules_installed = False
        logger.warning("ALL STATIC RULES REMOVED (differential test mode)")
        return {"status": "static_rules_removed", "switches": len(self.datapaths)}

    def reinstall_static_rules(self) -> Dict[str, Any]:
        """Re-install static rules after differential test."""
        for dpid, datapath in self.datapaths.items():
            self._install_all_static_rules(datapath)
        self.static_rules_installed = True
        logger.info("Static rules reinstalled on all switches")
        return {"status": "static_rules_reinstalled", "switches": len(self.datapaths)}

    # Flow Dump

    def get_flow_stats(self) -> Dict[int, List[Dict[str, Any]]]:
        """
        Request flow stats from all connected switches.
        Returns {dpid: [flow_entries...]}.

        Note: This sends an OFPFlowStatsRequest and collects replies.
        For synchronous REST usage, we use the Ryu stats REST API approach.
        Here we return cached datapaths info; for full stats, use ovs-ofctl.
        """
        result = {}
        for dpid, datapath in self.datapaths.items():
            result[dpid] = {
                "dpid": f"{dpid:016x}",
                "connected": True,
                "static_rules_installed": self.static_rules_installed,
            }
        return result

    # Packet-In Handler

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        """L2 learning switch for traffic not matched by security policies."""
        msg = ev.msg
        datapath = msg.datapath
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser
        in_port = msg.match["in_port"]

        pkt = packet.Packet(msg.data)
        eth = pkt.get_protocols(ethernet.ethernet)[0]
        if eth.ethertype == ether_types.ETH_TYPE_LLDP:
            return

        dst = eth.dst
        src = eth.src
        dpid = datapath.id
        self.mac_to_port.setdefault(dpid, {})
        self.mac_to_port[dpid][src] = in_port

        out_port = self.mac_to_port[dpid].get(dst, ofproto.OFPP_FLOOD)
        actions = [parser.OFPActionOutput(out_port)]

        if out_port != ofproto.OFPP_FLOOD:
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst, eth_src=src)
            if msg.buffer_id != ofproto.OFP_NO_BUFFER:
                self._add_flow(datapath, PRIORITY_LOW, match, actions,
                               buffer_id=msg.buffer_id)
                return
            self._add_flow(datapath, PRIORITY_LOW, match, actions)

        data = msg.data if msg.buffer_id == ofproto.OFP_NO_BUFFER else None
        out = parser.OFPPacketOut(
            datapath=datapath, buffer_id=msg.buffer_id,
            in_port=in_port, actions=actions, data=data,
        )
        datapath.send_msg(out)

    # Flow Installation Helper

    def _add_flow(self, datapath, priority, match, actions=None,
                  instructions=None, buffer_id=None,
                  idle_timeout=0, hard_timeout=0):
        """Install a single OpenFlow 1.3 flow entry on the given switch."""
        ofproto = datapath.ofproto
        parser = datapath.ofproto_parser

        if instructions is None:
            inst = [parser.OFPInstructionActions(
                ofproto.OFPIT_APPLY_ACTIONS, actions if actions else []
            )]
        else:
            inst = instructions

        kwargs = dict(
            datapath=datapath,
            priority=priority,
            match=match,
            instructions=inst,
            idle_timeout=idle_timeout,
            hard_timeout=hard_timeout,
        )
        if buffer_id is not None and buffer_id != ofproto.OFP_NO_BUFFER:
            kwargs["buffer_id"] = buffer_id

        mod = parser.OFPFlowMod(**kwargs)
        datapath.send_msg(mod)


# REST API CONTROLLER

class PolicyRESTController(ControllerBase):
    """
    REST API for dynamic SDN policy management.

    Called by the backend application (backend/sdn_client/client.py) when
    AI audit state changes require real-time network enforcement.
    """

    def __init__(self, req, link, data, **config):
        super().__init__(req, link, data, **config)
        self.app: XAIAuditController = data[APP_NAME]

    #

    @route(APP_NAME, "/policy/block_host", methods=["POST"])
    def api_block_host(self, req, **kwargs):
        """
        Block a host at the switch level due to integrity failure.

        Request: {"host_ip": "10.0.0.6", "inference_id": "...", "reason": "..."}
        Response: {"status": "blocked", "host_ip": "...", ...}
        """
        try:
            body = json.loads(req.body) if req.body else {}
        except (json.JSONDecodeError, ValueError):
            return self._json_response({"error": "invalid JSON"}, 400)

        host_ip = body.get("host_ip", "").strip()
        if not host_ip:
            return self._json_response({"error": "host_ip required"}, 400)

        result = self.app.block_host(
            host_ip=host_ip,
            inference_id=body.get("inference_id", ""),
            reason=body.get("reason", "integrity_failure"),
        )
        return self._json_response(result)

    #

    @route(APP_NAME, "/policy/quarantine_host", methods=["POST"])
    def api_quarantine_host(self, req, **kwargs):
        """
        Quarantine a host based on AI fraud risk score.

        Request: {"host_ip": "...", "fraud_score": 0.95, "inference_id": "..."}
        """
        try:
            body = json.loads(req.body) if req.body else {}
        except (json.JSONDecodeError, ValueError):
            return self._json_response({"error": "invalid JSON"}, 400)

        host_ip = body.get("host_ip", "").strip()
        if not host_ip:
            return self._json_response({"error": "host_ip required"}, 400)

        fraud_score = float(body.get("fraud_score", 0.0))
        result = self.app.quarantine_host(
            host_ip=host_ip,
            fraud_score=fraud_score,
            inference_id=body.get("inference_id", ""),
        )
        return self._json_response(result)

    #

    @route(APP_NAME, "/policy/block_host", methods=["DELETE"])
    def api_unblock_host(self, req, **kwargs):
        """Remove dynamic block for a host (administrative clearance)."""
        try:
            body = json.loads(req.body) if req.body else {}
        except (json.JSONDecodeError, ValueError):
            return self._json_response({"error": "invalid JSON"}, 400)

        host_ip = body.get("host_ip", "").strip()
        if not host_ip:
            return self._json_response({"error": "host_ip required"}, 400)

        result = self.app.unblock_host(host_ip)
        return self._json_response(result)

    #

    @route(APP_NAME, "/policy/blocks", methods=["GET"])
    def api_list_blocks(self, req, **kwargs):
        """Return all currently dynamically blocked hosts."""
        hosts = [
            {"host_ip": ip, **info}
            for ip, info in self.app.blocked_hosts.items()
        ]
        return self._json_response(hosts)

    #

    @route(APP_NAME, "/flows", methods=["GET"])
    def api_get_flows(self, req, **kwargs):
        """
        Return switch connectivity info and static rule status.
        For full OpenFlow flow dumps, use: ovs-ofctl dump-flows <switch> -O OpenFlow13
        This endpoint confirms switches are connected and rules are installed.
        """
        stats = self.app.get_flow_stats()
        return self._json_response({
            "switches": stats,
            "static_rules_installed": self.app.static_rules_installed,
            "dynamic_blocks_active": len(self.app.blocked_hosts),
            "blocked_hosts": list(self.app.blocked_hosts.keys()),
        })

    #

    @route(APP_NAME, "/policy/static_rules", methods=["DELETE"])
    def api_remove_static(self, req, **kwargs):
        """
        Remove all static security rules for differential testing.

        Experimental protocol:
          1. Run S2 (h6 → h3:8000) with rules → packets dropped (pcap shows 0)
          2. DELETE /policy/static_rules
          3. Re-run S2 → packets now arrive (pcap shows >0)
          4. This proves enforcement was at switch level, not application layer
          5. POST /policy/reinstall_static to restore
        """
        result = self.app.remove_static_rules()
        return self._json_response(result)

    #

    @route(APP_NAME, "/policy/reinstall_static", methods=["POST"])
    def api_reinstall_static(self, req, **kwargs):
        """Re-install static rules after differential test."""
        result = self.app.reinstall_static_rules()
        return self._json_response(result)

    #

    @route(APP_NAME, "/health", methods=["GET"])
    def api_health(self, req, **kwargs):
        """Controller health and status."""
        return self._json_response({
            "status": "ok",
            "switches_connected": len(self.app.datapaths),
            "static_rules_installed": self.app.static_rules_installed,
            "dynamic_blocks_active": len(self.app.blocked_hosts),
            "blocked_hosts": list(self.app.blocked_hosts.keys()),
            "config": {
                "whitelisted_ips": list(WHITELISTED_IPS),
                "ml_api": f"{ML_API_IP}:{ML_API_PORT}",
                "ipfs": f"{IPFS_IP}:{IPFS_WRITE_PORT}",
                "blockchain": f"{BLOCKCHAIN_IP}:{BLOCKCHAIN_PORT}",
                "rate_limit_pps": RATE_LIMIT_PPS,
                "quarantine_threshold": FRAUD_QUARANTINE_THRESHOLD,
            },
        })

    #

    @staticmethod
    def _json_response(data, status=200):
        return Response(
            content_type="application/json",
            charset="utf-8",
            body=json.dumps(data, default=str),
            status=status,
        )
