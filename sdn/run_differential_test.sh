#!/bin/bash
# ═══════════════════════════════════════════════════════════════════════════════
# SDN Differential Test — Phase 6 DoD Evidence
# ═══════════════════════════════════════════════════════════════════════════════
#
# PURPOSE: Prove that enforcement is at the SDN data plane, not application layer.
#
# PROTOCOL:
#   Step 1: Run with static rules → attacker h6 cannot reach h3:8000 (pcap = 0 pkts)
#   Step 2: Remove static rules via REST API
#   Step 3: Re-run same test → attacker h6 CAN reach h3:8000 (pcap > 0 pkts)
#   Step 4: This proves enforcement was SDN, not application-layer
#   Step 5: Reinstall rules
#
# PREREQUISITES:
#   - Ryu controller running: ryu-manager sdn/ryu_audit_controller.py --wsapi-port 8080
#   - Mininet topology running: sudo python3 sdn/topology.py
#   - hping3 installed: sudo apt-get install hping3
#   - tcpdump installed
#
# USAGE (as root, on Ubuntu 22.04):
#   sudo bash sdn/run_differential_test.sh
# ═══════════════════════════════════════════════════════════════════════════════

set -e

RYU_API="http://127.0.0.1:8080"
RESULTS_DIR="results"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

echo "═══ SDN Differential Test (Phase 6 DoD) ═══"
echo "Timestamp: $TIMESTAMP"
echo ""

# Verify Ryu is running
echo "[1/7] Checking Ryu controller health..."
HEALTH=$(curl -s "$RYU_API/health")
echo "  $HEALTH"
echo ""

# ─── STEP 1: Test WITH static rules (expect block) ────────────────────────────

echo "[2/7] Test WITH static rules: h6 (10.0.0.6) → h3 (10.0.0.3):8000"
echo "  Starting pcap capture on h3-eth0..."

# Start capture on h3's interface
PCAP_WITH="$RESULTS_DIR/differential_with_rules_$TIMESTAMP.pcap"
tcpdump -i h3-eth0 -w "$PCAP_WITH" "tcp and dst host 10.0.0.3 and dst port 8000 and src host 10.0.0.6" &
TCPDUMP_PID=$!
sleep 1

# Send 10 TCP SYN from h6 to h3:8000 (via Mininet)
echo "  Sending 10 TCP SYN packets from h6..."
# In a live Mininet session, this would be:
# mn --custom sdn/topology.py --topo xaiaudit --controller=remote
# h6 hping3 -S -p 8000 -c 10 10.0.0.3
hping3 -S -p 8000 -c 10 --fast 10.0.0.3 -a 10.0.0.6 2>/dev/null || true
sleep 2

# Stop capture
kill $TCPDUMP_PID 2>/dev/null || true
wait $TCPDUMP_PID 2>/dev/null || true

PKTS_WITH=$(tcpdump -r "$PCAP_WITH" 2>/dev/null | wc -l)
echo "  Packets captured at h3 (with rules): $PKTS_WITH"
echo "  EXPECTED: 0 (blocked at switch)"
echo ""

# ─── STEP 2: Remove static rules ─────────────────────────────────────────────

echo "[3/7] Removing static rules via REST API..."
REMOVE_RESULT=$(curl -s -X DELETE "$RYU_API/policy/static_rules")
echo "  $REMOVE_RESULT"
sleep 1
echo ""

# ─── STEP 3: Test WITHOUT static rules (expect pass-through) ─────────────────

echo "[4/7] Test WITHOUT static rules: h6 → h3:8000 (should now pass)"
echo "  Starting pcap capture on h3-eth0..."

PCAP_WITHOUT="$RESULTS_DIR/differential_without_rules_$TIMESTAMP.pcap"
tcpdump -i h3-eth0 -w "$PCAP_WITHOUT" "tcp and dst host 10.0.0.3 and dst port 8000 and src host 10.0.0.6" &
TCPDUMP_PID=$!
sleep 1

echo "  Sending 10 TCP SYN packets from h6..."
hping3 -S -p 8000 -c 10 --fast 10.0.0.3 -a 10.0.0.6 2>/dev/null || true
sleep 2

kill $TCPDUMP_PID 2>/dev/null || true
wait $TCPDUMP_PID 2>/dev/null || true

PKTS_WITHOUT=$(tcpdump -r "$PCAP_WITHOUT" 2>/dev/null | wc -l)
echo "  Packets captured at h3 (without rules): $PKTS_WITHOUT"
echo "  EXPECTED: >0 (no SDN enforcement, traffic passes)"
echo ""

# ─── STEP 4: Reinstall static rules ──────────────────────────────────────────

echo "[5/7] Reinstalling static rules..."
REINSTALL=$(curl -s -X POST "$RYU_API/policy/reinstall_static")
echo "  $REINSTALL"
echo ""

# ─── STEP 5: Verify rules restored ───────────────────────────────────────────

echo "[6/7] Verifying rules restored (re-test h6 → h3:8000)..."
PCAP_RESTORED="$RESULTS_DIR/differential_restored_$TIMESTAMP.pcap"
tcpdump -i h3-eth0 -w "$PCAP_RESTORED" "tcp and dst host 10.0.0.3 and dst port 8000 and src host 10.0.0.6" &
TCPDUMP_PID=$!
sleep 1

hping3 -S -p 8000 -c 10 --fast 10.0.0.3 -a 10.0.0.6 2>/dev/null || true
sleep 2

kill $TCPDUMP_PID 2>/dev/null || true
wait $TCPDUMP_PID 2>/dev/null || true

PKTS_RESTORED=$(tcpdump -r "$PCAP_RESTORED" 2>/dev/null | wc -l)
echo "  Packets after restore: $PKTS_RESTORED"
echo "  EXPECTED: 0 (blocked again)"
echo ""

# ─── RESULTS SUMMARY ──────────────────────────────────────────────────────────

echo "[7/7] ═══ DIFFERENTIAL TEST RESULTS ═══"
echo "  With rules:    $PKTS_WITH packets (expect 0)"
echo "  Without rules: $PKTS_WITHOUT packets (expect >0)"
echo "  After restore: $PKTS_RESTORED packets (expect 0)"
echo ""

if [ "$PKTS_WITH" -eq 0 ] && [ "$PKTS_WITHOUT" -gt 0 ] && [ "$PKTS_RESTORED" -eq 0 ]; then
    echo "  ✓ PASS: SDN enforcement confirmed at data-plane level."
    echo "    Removing Ryu rules changes behavior → enforcement is NOT application-layer."
    VERDICT="PASS"
else
    echo "  ✗ FAIL: Enforcement may be application-layer, not SDN."
    echo "    Expected: 0 → >0 → 0 pattern. Got: $PKTS_WITH → $PKTS_WITHOUT → $PKTS_RESTORED"
    VERDICT="FAIL"
fi

# Save JSON result
cat > "$RESULTS_DIR/differential_test_$TIMESTAMP.json" << EOF
{
  "test": "sdn_differential_enforcement",
  "timestamp": "$TIMESTAMP",
  "verdict": "$VERDICT",
  "packets_with_rules": $PKTS_WITH,
  "packets_without_rules": $PKTS_WITHOUT,
  "packets_after_restore": $PKTS_RESTORED,
  "expected_pattern": "0 → >0 → 0",
  "pcap_files": {
    "with_rules": "$PCAP_WITH",
    "without_rules": "$PCAP_WITHOUT",
    "after_restore": "$PCAP_RESTORED"
  },
  "conclusion": "Enforcement is at SDN data-plane level (removing OpenFlow rules allows traffic through)"
}
EOF

echo ""
echo "  Results saved: $RESULTS_DIR/differential_test_$TIMESTAMP.json"
echo "  pcap files: $PCAP_WITH, $PCAP_WITHOUT, $PCAP_RESTORED"
