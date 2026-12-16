#!/usr/bin/env python3
"""
Unit tests for SDN topology and controller configuration.

These tests validate the configuration constants and topology structure
without requiring a live Mininet or Ryu installation.
"""

import sys
import os
import importlib
import types
import unittest

# ── Stub out Mininet so tests run without it installed ────────────────────────

def _make_mininet_stubs():
    """Create minimal stubs for Mininet modules."""
    for mod_name in [
        "mininet",
        "mininet.net",
        "mininet.node",
        "mininet.topo",
        "mininet.log",
        "mininet.cli",
        "mininet.link",
    ]:
        if mod_name not in sys.modules:
            stub = types.ModuleType(mod_name)
            sys.modules[mod_name] = stub

    # Topo base class
    class _Topo:
        def __init__(self):
            self._hosts = []
            self._switches = []
            self._links = []

        def build(self, **opts):
            pass

        def addHost(self, name, **opts):
            self._hosts.append(name)
            return name

        def addSwitch(self, name, **opts):
            self._switches.append(name)
            return name

        def addLink(self, a, b, **opts):
            self._links.append((a, b))
            return (a, b)

    sys.modules["mininet.topo"].Topo = _Topo
    sys.modules["mininet.net"].Mininet = object
    sys.modules["mininet.node"].RemoteController = object
    sys.modules["mininet.node"].OVSKernelSwitch = object
    sys.modules["mininet.log"].setLogLevel = lambda *a, **k: None
    sys.modules["mininet.log"].info = lambda *a, **k: None
    sys.modules["mininet.cli"].CLI = object
    sys.modules["mininet.link"].TCLink = object


# ── Stub out Ryu so tests run without it installed ────────────────────────────

def _make_ryu_stubs():
    for mod_name in [
        "ryu",
        "ryu.base",
        "ryu.base.app_manager",
        "ryu.controller",
        "ryu.controller.ofp_event",
        "ryu.controller.handler",
        "ryu.ofproto",
        "ryu.ofproto.ofproto_v1_3",
        "ryu.lib",
        "ryu.lib.packet",
        "ryu.lib.packet.packet",
        "ryu.lib.packet.ethernet",
        "ryu.lib.packet.ipv4",
        "ryu.lib.packet.tcp",
        "ryu.lib.packet.ether_types",
        "ryu.lib.hub",
        "ryu.app",
        "ryu.app.wsgi",
        "webob",
        "webob.exc",
    ]:
        if mod_name not in sys.modules:
            stub = types.ModuleType(mod_name)
            sys.modules[mod_name] = stub

    class _RyuApp:
        OFP_VERSIONS = []
        _CONTEXTS = {}
        def __init__(self, *a, **k):
            self.mac_to_port = {}

    sys.modules["ryu.base.app_manager"].RyuApp = _RyuApp
    sys.modules["ryu.controller.handler"].set_ev_cls = lambda *a, **k: (lambda f: f)
    sys.modules["ryu.controller.handler"].CONFIG_DISPATCHER = "config"
    sys.modules["ryu.controller.handler"].MAIN_DISPATCHER = "main"
    sys.modules["ryu.ofproto.ofproto_v1_3"].OFP_VERSION = 4
    sys.modules["ryu.lib.packet.ether_types"].ETH_TYPE_IP = 0x0800
    sys.modules["ryu.lib.packet.ether_types"].ETH_TYPE_LLDP = 0x88CC
    sys.modules["ryu.lib.packet.packet"].Packet = object
    sys.modules["ryu.lib.packet.ethernet"].ethernet = object
    sys.modules["ryu.lib.packet.ipv4"].ipv4 = object
    sys.modules["ryu.lib.packet.tcp"].tcp = object
    sys.modules["ryu.lib.hub"].sleep = lambda t: None

    # Stub ryu.app.wsgi
    class _ControllerBase:
        def __init__(self, *a, **k):
            pass
    class _WSGIApplication:
        def register(self, *a, **k):
            pass
    def _route(*a, **k):
        return lambda f: f
    sys.modules["ryu.app.wsgi"].ControllerBase = _ControllerBase
    sys.modules["ryu.app.wsgi"].WSGIApplication = _WSGIApplication
    sys.modules["ryu.app.wsgi"].route = _route

    # Stub webob
    class _Response:
        def __init__(self, *a, **k):
            pass
    sys.modules["webob"].Response = _Response
    sys.modules["webob.exc"] = types.ModuleType("webob.exc")

    # Add event classes required by @set_ev_cls decorators in controller.py
    ofp_event = sys.modules["ryu.controller.ofp_event"]
    ofp_event.EventOFPSwitchFeatures = type("EventOFPSwitchFeatures", (), {})
    ofp_event.EventOFPPacketIn = type("EventOFPPacketIn", (), {})


_make_mininet_stubs()
_make_ryu_stubs()

# Now import the modules under test
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from sdn.topology import XAIAuditTopology, CONTROLLER_IP, CONTROLLER_PORT
from sdn import controller as ctrl_mod


class TestTopologyConfiguration(unittest.TestCase):
    def setUp(self):
        self.topo = XAIAuditTopology()
        self.topo.build()

    def test_has_three_switches(self):
        self.assertEqual(len(self.topo._switches), 3)

    def test_has_six_hosts(self):
        self.assertEqual(len(self.topo._hosts), 6)

    def test_switch_names(self):
        self.assertIn("s1", self.topo._switches)
        self.assertIn("s2", self.topo._switches)
        self.assertIn("s3", self.topo._switches)

    def test_host_names(self):
        for h in ["h1", "h2", "h3", "h4", "h5", "h6"]:
            self.assertIn(h, self.topo._hosts)

    def test_link_count(self):
        # 6 host–switch links + 2 switch–switch links = 8
        self.assertEqual(len(self.topo._links), 8)

    def test_controller_defaults(self):
        self.assertEqual(CONTROLLER_IP, "127.0.0.1")
        self.assertEqual(CONTROLLER_PORT, 6633)


class TestControllerPolicyConfig(unittest.TestCase):
    def test_whitelisted_ips_contains_h1_h2(self):
        self.assertIn("10.0.0.1", ctrl_mod.WHITELISTED_IPS)
        self.assertIn("10.0.0.2", ctrl_mod.WHITELISTED_IPS)

    def test_ml_api_ip(self):
        self.assertEqual(ctrl_mod.ML_API_IP, "10.0.0.3")

    def test_ml_api_port(self):
        self.assertEqual(ctrl_mod.ML_API_PORT, 8000)

    def test_ipfs_ip(self):
        self.assertEqual(ctrl_mod.IPFS_IP, "10.0.0.4")

    def test_ipfs_write_port(self):
        self.assertEqual(ctrl_mod.IPFS_WRITE_PORT, 5001)

    def test_blockchain_ip(self):
        self.assertEqual(ctrl_mod.BLOCKCHAIN_IP, "10.0.0.5")

    def test_blockchain_port(self):
        self.assertEqual(ctrl_mod.BLOCKCHAIN_PORT, 8545)

    def test_rate_limit_pps_positive(self):
        self.assertGreater(ctrl_mod.RATE_LIMIT_PPS, 0)

    def test_priority_ordering(self):
        self.assertGreater(ctrl_mod.PRIORITY_HIGH, ctrl_mod.PRIORITY_MEDIUM)
        self.assertGreater(ctrl_mod.PRIORITY_MEDIUM, ctrl_mod.PRIORITY_LOW)
        self.assertGreater(ctrl_mod.PRIORITY_LOW, ctrl_mod.PRIORITY_DEFAULT)

    def test_unauthorized_host_not_whitelisted(self):
        self.assertNotIn("10.0.0.6", ctrl_mod.WHITELISTED_IPS)


if __name__ == "__main__":
    unittest.main()
