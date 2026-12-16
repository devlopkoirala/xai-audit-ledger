#!/usr/bin/env python3
"""
Mininet topology for SDN-enforced XAI Audit Ledger.

Topology:
  s1 ── h1 (whitelisted ML client)
      ── h2 (whitelisted ML client)
  s2 ── h3 (backend API server)
      ── h4 (IPFS node)
  s3 ── h5 (blockchain node)
      ── h6 (unauthorized attacker)

  s1 ─── s2 ─── s3  (linear core)

Controller: Ryu (remote, OpenFlow 1.3)
"""

import os
import sys
import time

try:
    from mininet.net import Mininet
    from mininet.node import RemoteController, OVSKernelSwitch
    from mininet.topo import Topo
    from mininet.log import setLogLevel, info
    from mininet.cli import CLI
    from mininet.link import TCLink
except ImportError:
    print(
        "Mininet is not installed. Install with: sudo apt-get install mininet",
        file=sys.stderr,
    )
    sys.exit(1)

CONTROLLER_IP = os.getenv("RYU_CONTROLLER_IP", "127.0.0.1")
CONTROLLER_PORT = int(os.getenv("RYU_CONTROLLER_PORT", "6633"))


class XAIAuditTopology(Topo):
    """
    3-switch, 6-host topology for SDN-enforced XAI audit pipeline.

    Hosts:
      h1 (10.0.0.1) – whitelisted ML API client
      h2 (10.0.0.2) – whitelisted ML API client
      h3 (10.0.0.3) – backend API server
      h4 (10.0.0.4) – IPFS node
      h5 (10.0.0.5) – blockchain (Ethereum) node
      h6 (10.0.0.6) – unauthorized attacker host
    """

    def build(self, **opts):
        # Add switches
        s1 = self.addSwitch("s1", protocols="OpenFlow13")
        s2 = self.addSwitch("s2", protocols="OpenFlow13")
        s3 = self.addSwitch("s3", protocols="OpenFlow13")

        # Add hosts
        h1 = self.addHost("h1", ip="10.0.0.1/24", mac="00:00:00:00:00:01")
        h2 = self.addHost("h2", ip="10.0.0.2/24", mac="00:00:00:00:00:02")
        h3 = self.addHost("h3", ip="10.0.0.3/24", mac="00:00:00:00:00:03")
        h4 = self.addHost("h4", ip="10.0.0.4/24", mac="00:00:00:00:00:04")
        h5 = self.addHost("h5", ip="10.0.0.5/24", mac="00:00:00:00:00:05")
        h6 = self.addHost("h6", ip="10.0.0.6/24", mac="00:00:00:00:00:06")

        # Host–switch links with bandwidth/latency constraints
        link_opts = dict(bw=100, delay="2ms", loss=0)
        self.addLink(h1, s1, **link_opts)
        self.addLink(h2, s1, **link_opts)
        self.addLink(h3, s2, **link_opts)
        self.addLink(h4, s2, **link_opts)
        self.addLink(h5, s3, **link_opts)
        self.addLink(h6, s3, **link_opts)

        # Switch–switch core links
        core_opts = dict(bw=1000, delay="1ms", loss=0)
        self.addLink(s1, s2, **core_opts)
        self.addLink(s2, s3, **core_opts)


def run_topology(interactive: bool = True):
    setLogLevel("info")
    topo = XAIAuditTopology()

    net = Mininet(
        topo=topo,
        controller=RemoteController(
            "c0",
            ip=CONTROLLER_IP,
            port=CONTROLLER_PORT,
            protocols="OpenFlow13",
        ),
        switch=OVSKernelSwitch,
        link=TCLink,
        autoSetMacs=False,
    )

    net.start()
    info("*** Topology started\n")

    time.sleep(2)  # Allow controller to install initial flows

    info("*** Host IPs:\n")
    for host in net.hosts:
        info(f"  {host.name}: {host.IP()}\n")

    if interactive:
        CLI(net)

    net.stop()


if __name__ == "__main__":
    run_topology(interactive=True)
