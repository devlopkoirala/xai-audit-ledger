
import json
import logging
import os
import time
from typing import Any, Dict, List

from ryu.base import app_manager
from ryu.controller import ofp_event
from ryu.controller.handler import CONFIG_DISPATCHER, MAIN_DISPATCHER, set_ev_cls
from ryu.ofproto import ofproto_v1_3
from ryu.lib.packet import packet, ethernet, ipv4, tcp, ether_types
from ryu.app.wsgi import ControllerBase, WSGIApplication, route
from webob import Response
import webob.exc

logger = logging.getLogger("XAIAuditController")

# Network policy configuration

WHITELISTED_IPS = set(
    os.getenv("WHITELISTED_IPS", "10.0.0.1,10.0.0.2").split(",")
)

ML_API_IP             = os.getenv("ML_API_IP", "10.0.0.3")
ML_API_PORT           = int(os.getenv("ML_API_PORT", "8000"))
IPFS_IP               = os.getenv("IPFS_IP", "10.0.0.4")
IPFS_WRITE_PORT       = int(os.getenv("IPFS_WRITE_PORT", "5001"))
BLOCKCHAIN_IP         = os.getenv("BLOCKCHAIN_IP", "10.0.0.5")
BLOCKCHAIN_PORT       = int(os.getenv("BLOCKCHAIN_PORT", "8545"))
RATE_LIMIT_PPS        = int(os.getenv("RATE_LIMIT_PPS", "10"))

FRAUD_QUARANTINE_THRESHOLD = float(os.getenv("FRAUD_QUARANTINE_THRESHOLD", "0.9"))

# Flow table priority levels
PRIORITY_DYNAMIC  = 200   # Dynamic (audit-state-driven) rules — highest
PRIORITY_HIGH     = 100   # Static whitelist/block rules
PRIORITY_MEDIUM   = 50    # Static allow rules
PRIORITY_LOW      = 10    # L2 learning switch fallback
PRIORITY_DEFAULT  = 1     # Table-miss

APP_NAME = "xai_audit_controller"


class XAIAuditController(app_manager.RyuApp):
    """
    Ryu application implementing static + dynamic SDN enforcement.

    Dynamic behaviour: the controller receives audit state events from the
    backend REST API and immediately installs or removes OpenFlow drop rules
    at the switch level.
    """

    OFP_VERSIONS = [ofproto_v1_3.OFP_VERSION]
    _CONTEXTS = {"wsgi": WSGIApplication}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.mac_to_port = {}
        self.datapaths: Dict[int, Any] = {}
        self.blocked_hosts: Dict[str, Dict[str, Any]] = {}

        wsgi = kwargs["wsgi"]
        wsgi.register(PolicyController, {APP_NAME: self})

        logger.info("XAIAuditController started (static + dynamic enforcement)")
        logger.info("  Whitelisted IPs: %s", WHITELISTED_IPS)
        logger.info("  Fraud quarantine threshold: %.2f", FRAUD_QUARANTINE_THRESHOLD)

    # Switch connection

    @set_ev_cls(ofp_event.EventOFPSwitchFeatures, CONFIG_DISPATCHER)
    def switch_features_handler(self, ev):
        datapath = ev.msg.datapath
        self.datapaths[datapath.id] = datapath
        logger.info("Switch connected: dpid=%016x", datapath.id)

        ofproto = datapath.ofproto
        parser  = datapath.ofproto_parser
        match   = parser.OFPMatch()
        actions = [parser.OFPActionOutput(ofproto.OFPP_CONTROLLER, ofproto.OFPCML_NO_BUFFER)]
        self._add_flow(datapath, PRIORITY_DEFAULT, match, actions)

        self._install_whitelist_policy(datapath)
        self._install_ipfs_block_policy(datapath)
        self._install_rate_limit_policy(datapath)

    # Static Policy 1: ML API whitelist

    def _install_whitelist_policy(self, datapath):
        """Allow only whitelisted IPs to reach ML_API_IP:ML_API_PORT. Drop all others."""
        parser  = datapath.ofproto_parser
        ofproto = datapath.ofproto

        for src_ip in WHITELISTED_IPS:
            match = parser.OFPMatch(
                eth_type=ether_types.ETH_TYPE_IP,
                ipv4_src=src_ip,
                ipv4_dst=ML_API_IP,
                ip_proto=6,
                tcp_dst=ML_API_PORT,
            )
            actions = [parser.OFPActionOutput(ofproto.OFPP_NORMAL)]
            self._add_flow(datapath, PRIORITY_HIGH, match, actions)

        match = parser.OFPMatch(
            eth_type=ether_types.ETH_TYPE_IP,
            ipv4_dst=ML_API_IP,
            ip_proto=6,
            tcp_dst=ML_API_PORT,
        )
        self._add_flow(datapath, PRIORITY_MEDIUM, match, [])
        logger.info("Whitelist policy installed on dpid=%016x", datapath.id)

    # Static Policy 2: Block direct IPFS writes

    def _install_ipfs_block_policy(self, datapath):
        """Block all direct writes to IPFS_IP:IPFS_WRITE_PORT except from the backend server."""
        parser  = datapath.ofproto_parser
        ofproto = datapath.ofproto

        match = parser.OFPMatch(
            eth_type=ether_types.ETH_TYPE_IP,
            ipv4_dst=IPFS_IP,
            ip_proto=6,
            tcp_dst=IPFS_WRITE_PORT,
        )
        self._add_flow(datapath, PRIORITY_HIGH, match, [])

        match_backend = parser.OFPMatch(
            eth_type=ether_types.ETH_TYPE_IP,
            ipv4_src=ML_API_IP,
            ipv4_dst=IPFS_IP,
            ip_proto=6,
        )
        actions = [parser.OFPActionOutput(ofproto.OFPP_NORMAL)]
        self._add_flow(datapath, PRIORITY_MEDIUM, match_backend, actions)
        logger.info("IPFS block policy installed on dpid=%016x", datapath.id)

    # Static Policy 3: Rate-limit blockchain queries

    def _install_rate_limit_policy(self, datapath):
        """Rate-limit TCP traffic to BLOCKCHAIN_IP:BLOCKCHAIN_PORT via OpenFlow meter."""
        parser  = datapath.ofproto_parser
        ofproto = datapath.ofproto

        meter_id = 1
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
            meter_id=meter_id,
            bands=bands,
        )
        try:
            datapath.send_msg(meter_mod)
            logger.info("Meter %d installed: %d pps", meter_id, RATE_LIMIT_PPS)
        except Exception as exc:
            logger.warning("Meter install failed: %s", exc)

        match = parser.OFPMatch(
            eth_type=ether_types.ETH_TYPE_IP,
            ipv4_dst=BLOCKCHAIN_IP,
            ip_proto=6,
            tcp_dst=BLOCKCHAIN_PORT,
        )
        instructions = [
            parser.OFPInstructionMeter(meter_id),
            parser.OFPInstructionActions(
                ofproto.OFPIT_APPLY_ACTIONS,
                [parser.OFPActionOutput(ofproto.OFPP_NORMAL)],
            ),
        ]
        self._add_flow(datapath, PRIORITY_MEDIUM, match, instructions=instructions)
        logger.info("Rate-limit policy installed on dpid=%016x", datapath.id)

    # Dynamic Policy: block/quarantine host

    def block_host(
        self,
        host_ip: str,
        inference_id: str = "",
        reason: str = "integrity_failure",
    ) -> bool:
        """
        Install a priority-200 DROP rule for all traffic from host_ip on all switches.

        Called when verifyIntegrity() returns False or when fraud_score
        exceeds the quarantine threshold. Returns True if at least one
        switch was successfully updated.
        """
        if not self.datapaths:
            logger.warning("block_host: no switches connected; cannot enforce")
            return False

        self.blocked_hosts[host_ip] = {
            "reason":       reason,
            "inference_id": inference_id,
            "timestamp":    time.time(),
        }

        success = False
        for dpid, datapath in self.datapaths.items():
            parser = datapath.ofproto_parser
            match  = parser.OFPMatch(
                eth_type=ether_types.ETH_TYPE_IP,
                ipv4_src=host_ip,
            )
            self._add_flow(datapath, PRIORITY_DYNAMIC, match, [], hard_timeout=0)
            logger.info(
                "DYNAMIC BLOCK installed: host=%s dpid=%016x reason=%s inference_id=%s",
                host_ip, dpid, reason, inference_id,
            )
            success = True

        return success

    def unblock_host(self, host_ip: str) -> bool:
        """Remove the dynamic DROP rule for host_ip from all switches."""
        if host_ip not in self.blocked_hosts:
            return False

        for dpid, datapath in self.datapaths.items():
            parser  = datapath.ofproto_parser
            ofproto = datapath.ofproto
            match   = parser.OFPMatch(
                eth_type=ether_types.ETH_TYPE_IP,
                ipv4_src=host_ip,
            )
            mod = parser.OFPFlowMod(
                datapath=datapath,
                command=ofproto.OFPFC_DELETE,
                out_port=ofproto.OFPP_ANY,
                out_group=ofproto.OFPG_ANY,
                priority=PRIORITY_DYNAMIC,
                match=match,
            )
            datapath.send_msg(mod)
            logger.info("DYNAMIC BLOCK removed: host=%s dpid=%016x", host_ip, dpid)

        del self.blocked_hosts[host_ip]
        return True

    def quarantine_host(
        self,
        host_ip: str,
        fraud_score: float,
        inference_id: str = "",
    ) -> bool:
        """Block a host with a fraud-score reason. Threshold is configurable via env var."""
        if fraud_score < FRAUD_QUARANTINE_THRESHOLD:
            return False
        logger.warning(
            "QUARANTINE: host=%s fraud_score=%.4f inference_id=%s",
            host_ip, fraud_score, inference_id,
        )
        return self.block_host(
            host_ip=host_ip,
            inference_id=inference_id,
            reason=f"fraud_score={fraud_score:.4f}",
        )

    def get_blocked_hosts(self) -> List[Dict[str, Any]]:
        """Return all currently blocked hosts with reason and timestamp."""
        return [{"host_ip": ip, **info} for ip, info in self.blocked_hosts.items()]

    # Packet-in handler (L2 learning switch fallback)

    @set_ev_cls(ofp_event.EventOFPPacketIn, MAIN_DISPATCHER)
    def packet_in_handler(self, ev):
        msg      = ev.msg
        datapath = msg.datapath
        ofproto  = datapath.ofproto
        parser   = datapath.ofproto_parser
        in_port  = msg.match["in_port"]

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
        actions  = [parser.OFPActionOutput(out_port)]

        if out_port != ofproto.OFPP_FLOOD:
            match = parser.OFPMatch(in_port=in_port, eth_dst=dst, eth_src=src)
            if msg.buffer_id != ofproto.OFP_NO_BUFFER:
                self._add_flow(datapath, PRIORITY_LOW, match, actions,
                               buffer_id=msg.buffer_id)
                return
            self._add_flow(datapath, PRIORITY_LOW, match, actions)

        data = msg.data if msg.buffer_id == ofproto.OFP_NO_BUFFER else None
        out  = parser.OFPPacketOut(
            datapath=datapath,
            buffer_id=msg.buffer_id,
            in_port=in_port,
            actions=actions,
            data=data,
        )
        datapath.send_msg(out)

    # Helper

    def _add_flow(
        self,
        datapath,
        priority,
        match,
        actions=None,
        instructions=None,
        buffer_id=None,
        idle_timeout=0,
        hard_timeout=0,
    ):
        """Install a single OpenFlow 1.3 flow entry."""
        ofproto = datapath.ofproto
        parser  = datapath.ofproto_parser

        if instructions is None:
            instructions = [
                parser.OFPInstructionActions(
                    ofproto.OFPIT_APPLY_ACTIONS, actions or []
                )
            ]

        kwargs = dict(
            datapath=datapath,
            priority=priority,
            match=match,
            instructions=instructions,
            idle_timeout=idle_timeout,
            hard_timeout=hard_timeout,
        )
        if buffer_id is not None and buffer_id != ofproto.OFP_NO_BUFFER:
            kwargs["buffer_id"] = buffer_id

        mod = parser.OFPFlowMod(**kwargs)
        datapath.send_msg(mod)


# REST API Controller

class PolicyController(ControllerBase):
    """REST API for dynamic SDN policy management."""

    def __init__(self, req, link, data, **config):
        super().__init__(req, link, data, **config)
        self.xai_controller: XAIAuditController = data[APP_NAME]

    @route("policy", "/policy/block_host", methods=["POST"])
    def block_host(self, req, **kwargs):
        """Block a host based on audit integrity failure."""
        try:
            body         = json.loads(req.body)
            host_ip      = body.get("host_ip", "")
            inference_id = body.get("inference_id", "")
            reason       = body.get("reason", "integrity_failure")

            if not host_ip:
                return Response(
                    content_type="application/json",
                    body=json.dumps({"error": "host_ip required"}),
                    status=400,
                )

            success = self.xai_controller.block_host(
                host_ip=host_ip,
                inference_id=inference_id,
                reason=reason,
            )
            return Response(
                content_type="application/json",
                body=json.dumps({
                    "status": "blocked" if success else "no_switches_connected",
                    "host_ip": host_ip,
                    "reason": reason,
                    "inference_id": inference_id,
                    "timestamp": time.time(),
                }),
            )
        except Exception as exc:
            return Response(
                content_type="application/json",
                body=json.dumps({"error": str(exc)}),
                status=500,
            )

    @route("policy", "/policy/quarantine_host", methods=["POST"])
    def quarantine_host(self, req, **kwargs):
        """Quarantine a host based on fraud score from the AI model."""
        try:
            body         = json.loads(req.body)
            host_ip      = body.get("host_ip", "")
            fraud_score  = float(body.get("fraud_score", 0.0))
            inference_id = body.get("inference_id", "")

            if not host_ip:
                return Response(
                    content_type="application/json",
                    body=json.dumps({"error": "host_ip required"}),
                    status=400,
                )

            if fraud_score < FRAUD_QUARANTINE_THRESHOLD:
                return Response(
                    content_type="application/json",
                    body=json.dumps({
                        "status": "below_threshold",
                        "fraud_score": fraud_score,
                        "threshold": FRAUD_QUARANTINE_THRESHOLD,
                    }),
                )

            success = self.xai_controller.quarantine_host(
                host_ip=host_ip,
                fraud_score=fraud_score,
                inference_id=inference_id,
            )
            return Response(
                content_type="application/json",
                body=json.dumps({
                    "status": "quarantined" if success else "no_switches_connected",
                    "host_ip": host_ip,
                    "fraud_score": fraud_score,
                    "inference_id": inference_id,
                }),
            )
        except Exception as exc:
            return Response(
                content_type="application/json",
                body=json.dumps({"error": str(exc)}),
                status=500,
            )

    @route("policy", "/policy/block_host", methods=["DELETE"])
    def unblock_host(self, req, **kwargs):
        """Remove dynamic block for a host."""
        try:
            body    = json.loads(req.body)
            host_ip = body.get("host_ip", "")

            if not host_ip:
                return Response(
                    content_type="application/json",
                    body=json.dumps({"error": "host_ip required"}),
                    status=400,
                )

            cleared = self.xai_controller.unblock_host(host_ip)
            return Response(
                content_type="application/json",
                body=json.dumps({
                    "status": "cleared" if cleared else "not_blocked",
                    "host_ip": host_ip,
                }),
            )
        except Exception as exc:
            return Response(
                content_type="application/json",
                body=json.dumps({"error": str(exc)}),
                status=500,
            )

    @route("policy", "/policy/blocks", methods=["GET"])
    def list_blocks(self, req, **kwargs):
        """Return all currently blocked hosts."""
        return Response(
            content_type="application/json",
            body=json.dumps(self.xai_controller.get_blocked_hosts()),
        )

    @route("health", "/health", methods=["GET"])
    def health(self, req, **kwargs):
        return Response(
            content_type="application/json",
            body=json.dumps({
                "status":          "ok",
                "switches":        len(self.xai_controller.datapaths),
                "blocked_hosts":   len(self.xai_controller.blocked_hosts),
                "whitelisted_ips": list(WHITELISTED_IPS),
            }),
        )
