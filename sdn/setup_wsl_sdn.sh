#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════════════
# WSL2 SDN Environment Setup for XAI Audit Ledger
# Run this ONCE inside your Ubuntu 22.04 WSL2 terminal
# ═══════════════════════════════════════════════════════════════════════════════

set -e
echo "═══ XAI Audit Ledger — SDN Environment Setup ═══"
echo ""

# Step 1: System packages
echo "[1/6] Installing system packages (Mininet, OVS, hping3, tcpdump)..."
sudo apt update -qq
sudo apt install -y mininet openvswitch-switch openvswitch-testcontroller \
    hping3 tcpdump python3-pip python3-venv net-tools curl git

# Step 2: Start OVS service
echo ""
echo "[2/6] Starting Open vSwitch service..."
sudo service openvswitch-switch start
sudo ovs-vsctl show
echo "  ✓ OVS running"

# Step 3: Python venv for Ryu
echo ""
echo "[3/6] Creating Python venv and installing Ryu..."
cd ~
python3 -m venv sdn-env
source ~/sdn-env/bin/activate
pip install --quiet ryu eventlet==0.30.2 webob requests

# Step 4: Verify Mininet
echo ""
echo "[4/6] Verifying Mininet installation..."
sudo mn --test pingall --topo single,3 2>&1 | tail -3
echo "  ✓ Mininet works"

# Step 5: Copy project
echo ""
echo "[5/6] Copying project to WSL home directory..."
if [ ! -d ~/xai-audit-ledger ]; then
    cp -r /mnt/c/Users/koira/xai-audit-ledger ~/xai-audit-ledger
    echo "  ✓ Copied to ~/xai-audit-ledger"
else
    echo "  ✓ Already exists at ~/xai-audit-ledger (updating...)"
    cp -r /mnt/c/Users/koira/xai-audit-ledger/sdn ~/xai-audit-ledger/sdn
fi

# Step 6: Verify controller imports
echo ""
echo "[6/6] Verifying Ryu controller can load..."
source ~/sdn-env/bin/activate
cd ~/xai-audit-ledger
python3 -c "
from ryu.base import app_manager
from ryu.app.wsgi import WSGIApplication, ControllerBase, route
from ryu.ofproto import ofproto_v1_3
print('  ✓ All Ryu imports successful')
"

echo ""
echo "═══ SETUP COMPLETE ═══"
echo ""
echo "Next steps (run in separate terminals):"
echo ""
echo "  Terminal 1 (Ryu controller):"
echo "    source ~/sdn-env/bin/activate"
echo "    cd ~/xai-audit-ledger"
echo "    ryu-manager sdn/ryu_audit_controller.py --wsapi-port 8080 --ofp-tcp-listen-port 6633 --verbose"
echo ""
echo "  Terminal 2 (Mininet topology — needs sudo):"
echo "    cd ~/xai-audit-ledger"
echo "    sudo ~/sdn-env/bin/python3 sdn/topology.py"
echo ""
echo "  Terminal 3 (tests):"
echo "    curl http://127.0.0.1:8080/health"
echo ""
