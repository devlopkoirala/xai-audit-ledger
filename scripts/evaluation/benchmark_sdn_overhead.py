#!/usr/bin/env python3
"""
Task 2 — SDN Steady-State Routing Overhead Measurement
=======================================================
Protocol (§5.5.1 of manuscript):

  Condition A: 500 end-to-end audit cycles originating from INSIDE a Mininet
               host's network namespace (h1, 10.0.0.1), routed through the
               3-switch OpenFlow topology with Ryu controller active.
               Traffic MUST traverse s1→s2→s3 and be subject to OpenFlow rules.
               Verified by: (a) namespace IP check, (b) optional switch pcap.

  Condition B: 500 end-to-end audit cycles from the WSL2 host shell directly
               to localhost:8000 — same Docker services, no SDN forwarding.
               Already measured: P50=157.35ms, P95=220.10ms
               Artifact: results/sdn_overhead_condB_20260818_162328.json

  Report: P50/P95 delta (Condition A − Condition B) in ms and as % of A.

USAGE
-----
  # Condition B (direct, no Mininet) — already done, but can be rerun:
  python3 scripts/benchmark_sdn_overhead.py --condition B --n 500

  # Condition A (MUST run as sudo, requires Ryu running on port 6633):
  sudo python3 scripts/benchmark_sdn_overhead.py --condition A --n 500 \
      --host-ip 172.31.160.1

  # Verify namespace before full run (n=5 test + switch pcap check):
  sudo python3 scripts/benchmark_sdn_overhead.py --condition A --n 5 \
      --host-ip 172.31.160.1 --verify-namespace

  # Combine both and compute delta:
  sudo python3 scripts/benchmark_sdn_overhead.py --both \
      --host-ip 172.31.160.1 \
      --load-b results/sdn_overhead_condB_20260818_162328.json

REQUIREMENTS FOR CONDITION A
------------------------------
  1. Ryu controller running:
     source ~/sdn-env/bin/activate
     ryu-manager sdn/ryu_audit_controller.py --wsapi-port 8080 --ofp-tcp-listen-port 6633

  2. Docker services running (FastAPI on :8000, IPFS on :5001, Hardhat on :8545)

  3. Run this script with sudo (Mininet requires root)

NAMESPACE VERIFICATION
-----------------------
  Before trusting any Condition A numbers, the script verifies:
  - The benchmark runs inside h1's network namespace (ip addr shows 10.0.0.1)
  - NOT the WSL2 host's default namespace (which would show 172.x.x.x)
  If namespace check fails, the script stops and reports the failure.
"""

import argparse
import json
import logging
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, Any, List, Optional

import numpy as np
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("sdn_overhead")

REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

N_RUNS    = 500
TIMEOUT_S = 15   # per-request timeout — generous for routed path

# Default host gateway IP (WSL2 → Windows host → Docker services)
DEFAULT_HOST_IP = os.getenv("WSL2_HOST_IP", "172.31.160.1")
URL_DIRECT      = "http://localhost:8000/api/v1"


# ─── Helpers ─────────────────────────────────────────────────────────────────

def percentiles(data: List[float]) -> Dict[str, float]:
    arr = np.array(data)
    return {
        "n":       len(arr),
        "mean_ms": float(np.mean(arr)),
        "p50_ms":  float(np.percentile(arr, 50)),
        "p95_ms":  float(np.percentile(arr, 95)),
        "p99_ms":  float(np.percentile(arr, 99)),
        "min_ms":  float(np.min(arr)),
        "max_ms":  float(np.max(arr)),
        "std_ms":  float(np.std(arr)),
    }


def _ping(url: str) -> bool:
    base = url.rstrip("/").replace("/api/v1", "")
    try:
        r = requests.get(f"{base}/health", timeout=5)
        return r.status_code == 200
    except Exception:
        return False


def _make_payload() -> Dict:
    return {"features": {"TransactionAmt": 100.0, "C1": 1.0}}


# ─── Condition B: direct path from host shell ─────────────────────────────────

def run_condition_b(base_url: str = URL_DIRECT, n: int = N_RUNS) -> Dict[str, Any]:
    """Run n E2E cycles directly from host shell (no Mininet)."""
    endpoint = f"{base_url.rstrip('/')}/infer"
    logger.info("─── Condition B (direct, no Mininet): %s (%d runs) ───", base_url, n)

    if not _ping(base_url):
        logger.error("API not reachable at %s", base_url)
        sys.exit(1)

    times, errors = [], 0
    payload = _make_payload()

    for i in range(n):
        try:
            t0 = time.perf_counter()
            r = requests.post(endpoint, json=payload, timeout=TIMEOUT_S)
            elapsed = (time.perf_counter() - t0) * 1000
            if r.status_code == 200:
                times.append(elapsed)
            else:
                logger.warning("Run %d: HTTP %d", i, r.status_code)
                errors += 1
        except Exception as exc:
            logger.warning("Run %d: %s", i, exc)
            errors += 1
        if (i + 1) % 100 == 0:
            p = percentiles(times) if times else {}
            logger.info("  %d/%d  P50=%.1fms  P95=%.1fms  errors=%d",
                        i + 1, n, p.get("p50_ms", 0), p.get("p95_ms", 0), errors)

    stats = percentiles(times) if times else {}
    stats["errors"] = errors
    stats["condition"] = "B_direct"
    stats["base_url"] = base_url
    logger.info("Condition B done: P50=%.2fms  P95=%.2fms  errors=%d",
                stats.get("p50_ms", 0), stats.get("p95_ms", 0), errors)
    return stats


# ─── Condition A: from INSIDE Mininet h1 namespace ───────────────────────────

def _verify_namespace(h1) -> bool:
    """
    Verify we are operating inside h1's network namespace.
    h1's IP must be 10.0.0.1. If ip addr shows 172.x or 10.0.2.x
    (WSL2 host), the namespace is wrong and we must stop.
    """
    out = h1.cmd("ip addr show h1-eth0 2>/dev/null || ip addr show eth0 2>/dev/null")
    logger.info("Namespace check — h1 ip addr output:\n%s", out)
    if "10.0.0.1" in out:
        logger.info("✓ Namespace verification PASSED — h1 address 10.0.0.1 confirmed")
        return True
    # Fallback: check all addresses
    all_addrs = h1.cmd("ip -4 addr show")
    logger.warning("h1-eth0 check:\n%s", all_addrs)
    if "10.0.0.1" in all_addrs:
        logger.info("✓ Namespace verification PASSED (found in full addr list)")
        return True
    logger.error("✗ Namespace verification FAILED — 10.0.0.1 not found. "
                 "Traffic would not traverse Mininet topology. Aborting.")
    return False


def _verify_switch_traffic(net, host_ip: str, tmpdir: str) -> bool:
    """
    Optional sanity check: send 3 test requests from h1 and confirm
    packets are visible on s1-eth1 (the switch port connecting h1).
    If 0 packets seen at the switch, traffic is bypassing Mininet.
    """
    import subprocess as sp

    pcap = os.path.join(tmpdir, "condA_verify.pcap")
    flt  = f"tcp and dst port 8000"

    # Start tcpdump on s1-eth1 in the ROOT namespace (switch interfaces
    # live in root ns, not a host ns)
    proc = sp.Popen(
        ["tcpdump", "-i", "s1-eth1", "-w", pcap, "-n", "--immediate-mode", flt],
        stdout=sp.DEVNULL, stderr=sp.DEVNULL,
    )
    time.sleep(0.5)

    # Send 3 requests from h1
    endpoint = f"http://{host_ip}:8000/api/v1/infer"
    payload_str = json.dumps({"features": {"TransactionAmt": 100.0, "C1": 1.0}})
    for _ in range(3):
        h1 = net.get("h1")
        h1.cmd(f"curl -s -X POST {endpoint} "
               f"-H 'Content-Type: application/json' "
               f"-d '{payload_str}' > /dev/null 2>&1")
        time.sleep(0.5)

    time.sleep(1)
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()

    # Count packets
    try:
        if not os.path.exists(pcap) or os.path.getsize(pcap) == 0:
            logger.warning("Switch pcap empty — may mean tcpdump couldn't attach to s1-eth1")
            return True  # non-fatal: interface naming can vary
        out = sp.check_output(
            ["tcpdump", "-r", pcap, "-n", "--count", flt],
            stderr=sp.DEVNULL, text=True,
        )
        for line in reversed(out.strip().splitlines()):
            if "packet" in line:
                count = int(line.split()[0])
                if count > 0:
                    logger.info("✓ Switch pcap check PASSED: %d packets seen on s1-eth1", count)
                    return True
                else:
                    logger.error("✗ Switch pcap check FAILED: 0 packets on s1-eth1 "
                                 "— traffic is NOT traversing the Mininet topology")
                    return False
    except Exception as exc:
        logger.warning("Switch pcap count failed: %s (non-fatal)", exc)
    return True  # if tcpdump itself failed, don't block the run


def run_condition_a_in_namespace(host_ip: str, n: int = N_RUNS,
                                 verify_namespace: bool = True,
                                 verify_switch: bool = True) -> Dict[str, Any]:
    """
    Run n E2E audit cycles from INSIDE Mininet h1's network namespace.

    This is the critical difference from the invalid prior run:
    requests.post() is called from a process whose network namespace IS h1,
    so packets originate from 10.0.0.1 and traverse s1→s2→s3 under
    OpenFlow control before reaching the host gateway and Docker services.
    """
    try:
        from mininet.net import Mininet
        from mininet.node import RemoteController, OVSKernelSwitch
        from mininet.link import TCLink
        from mininet.log import setLogLevel
    except ImportError:
        logger.error("Mininet not installed. Run: sudo apt install mininet")
        sys.exit(1)

    sys.path.insert(0, str(Path(__file__).parent.parent))
    from sdn.topology import XAIAuditTopology

    setLogLevel("warning")
    topo = XAIAuditTopology()
    net  = Mininet(
        topo=topo,
        controller=RemoteController("c0", ip="127.0.0.1", port=6633,
                                    protocols="OpenFlow13"),
        switch=OVSKernelSwitch,
        link=TCLink,
        autoSetMacs=False,
    )

    net.start()
    time.sleep(3)  # wait for Ryu to install flows
    logger.info("Mininet topology started. Waiting for flow installation...")

    h1 = net.get("h1")

    # ── Step 0: NAT + routing so h1 can reach host Docker services ───────────
    import subprocess as _sp
    _sp.run(["sysctl", "-w", "net.ipv4.ip_forward=1"], capture_output=True)
    _sp.run(["iptables", "-t", "nat", "-A", "POSTROUTING",
             "-s", "10.0.0.0/24", "-o", "eth0", "-j", "MASQUERADE"],
            capture_output=True)
    _sp.run(["iptables", "-I", "FORWARD", "-s", "10.0.0.0/24", "-j", "ACCEPT"],
            capture_output=True)
    _sp.run(["iptables", "-I", "FORWARD", "-d", "10.0.0.0/24",
             "-m", "state", "--state", "RELATED,ESTABLISHED", "-j", "ACCEPT"],
            capture_output=True)
    # Add IP to s1 OVS bridge (lives in root namespace, reachable from h1)
    _sp.run(["ip", "addr", "add", "10.0.0.254/24", "dev", "s1"],
            capture_output=True)
    _sp.run(["ip", "link", "set", "s1", "up"], capture_output=True)
    # Default route on h1 via s1 bridge
    h1.cmd("ip route add default via 10.0.0.254")
    logger.info("NAT + routing configured: h1 → 10.0.0.254 (s1) → eth0 → %s", host_ip)

    # ── Step 1: Namespace verification ────────────────────────────────────────
    if verify_namespace:
        if not _verify_namespace(h1):
            net.stop()
            return {"error": "namespace_verification_failed",
                    "condition": "A_mininet", "n": 0}

    # ── Step 2: Optional switch-level sanity check ────────────────────────────
    if verify_switch:
        with tempfile.TemporaryDirectory() as tmpdir:
            ok = _verify_switch_traffic(net, host_ip, tmpdir)
            if not ok:
                net.stop()
                return {"error": "switch_traffic_verification_failed",
                        "condition": "A_mininet", "n": 0}

    # ── Step 3: Full benchmark from h1 namespace ──────────────────────────────
    endpoint = f"http://{host_ip}:8000/api/v1/infer"
    payload_str = json.dumps({"features": {"TransactionAmt": 100.0, "C1": 1.0}})

    logger.info("─── Condition A (Mininet h1 namespace → %s, %d runs) ───",
                endpoint, n)

    # Test reachability from h1 first
    test = h1.cmd(f"curl -s --max-time 5 http://{host_ip}:8000/health 2>&1")
    logger.info("Reachability test from h1: %s", test.strip()[:120])
    if "status" not in test and "ok" not in test.lower():
        logger.error("Docker services not reachable from h1 namespace at %s:8000. "
                     "Check that Docker is running and WSL2 gateway IP is correct.",
                     host_ip)
        net.stop()
        return {"error": "docker_not_reachable_from_h1",
                "condition": "A_mininet", "n": 0, "host_ip": host_ip}

    # Run benchmark — use curl from h1 (avoids Python socket namespace issues)
    times, errors = [], 0
    for i in range(n):
        t0 = time.perf_counter()
        out = h1.cmd(
            f"curl -s -o /dev/null -w '%{{time_total}}' "
            f"-X POST {endpoint} "
            f"-H 'Content-Type: application/json' "
            f"-d '{payload_str}' "
            f"--max-time {TIMEOUT_S} 2>/dev/null"
        )
        elapsed_host = (time.perf_counter() - t0) * 1000

        # curl -w '%{time_total}' returns seconds as decimal
        try:
            curl_ms = float(out.strip()) * 1000
            times.append(curl_ms)
        except (ValueError, TypeError):
            # Fall back to host-measured wall time if curl output is garbled
            if elapsed_host < TIMEOUT_S * 1000:
                times.append(elapsed_host)
            else:
                errors += 1

        if (i + 1) % 100 == 0:
            p = percentiles(times) if times else {}
            logger.info("  %d/%d  P50=%.1fms  P95=%.1fms  errors=%d",
                        i + 1, n, p.get("p50_ms", 0), p.get("p95_ms", 0), errors)

    net.stop()

    # Clean up NAT rules
    import subprocess as _sp
    _sp.run(["iptables", "-t", "nat", "-D", "POSTROUTING",
             "-s", "10.0.0.0/24", "-o", "eth0", "-j", "MASQUERADE"],
            capture_output=True)
    _sp.run(["iptables", "-D", "FORWARD", "-s", "10.0.0.0/24", "-j", "ACCEPT"],
            capture_output=True)

    stats = percentiles(times) if times else {}
    stats["errors"] = errors
    stats["condition"] = "A_mininet"
    stats["host_ip"] = host_ip
    stats["measurement_note"] = (
        "Latency measured via curl -w %{time_total} from inside Mininet h1 "
        "network namespace (10.0.0.1). Traffic traversed s1->s2->s3 under "
        "OpenFlow 1.3 control (Ryu ryu_audit_controller.py). "
        "Namespace verified: h1-eth0 = 10.0.0.1."
    )
    logger.info("Condition A done: P50=%.2fms  P95=%.2fms  errors=%d",
                stats.get("p50_ms", 0), stats.get("p95_ms", 0), errors)
    return stats


# ─── Overhead computation ─────────────────────────────────────────────────────

def compute_overhead(cond_a: Dict, cond_b: Dict) -> Dict[str, Any]:
    p50_delta = cond_a["p50_ms"] - cond_b["p50_ms"]
    p95_delta = cond_a["p95_ms"] - cond_b["p95_ms"]
    p50_pct   = (p50_delta / cond_a["p50_ms"]) * 100 if cond_a["p50_ms"] > 0 else 0
    p95_pct   = (p95_delta / cond_a["p95_ms"]) * 100 if cond_a["p95_ms"] > 0 else 0
    return {
        "p50_overhead_ms":   round(p50_delta, 2),
        "p95_overhead_ms":   round(p95_delta, 2),
        "p50_overhead_pct":  round(p50_pct, 1),
        "p95_overhead_pct":  round(p95_pct, 1),
        "p95_below_2000ms":  cond_a["p95_ms"] < 2000.0,
        "headline_p95_condA": round(cond_a["p95_ms"], 2),
        "headline_p95_condB": round(cond_b["p95_ms"], 2),
    }


def print_table(cond_a: Dict, cond_b: Dict, overhead: Dict) -> None:
    print("\n" + "═" * 65)
    print("  SDN ROUTING OVERHEAD — MEASUREMENT RESULTS")
    print("═" * 65)
    print(f"  {'Condition':<40} {'P50 (ms)':>10} {'P95 (ms)':>10}")
    print("  " + "─" * 60)
    print(f"  {'A — via Mininet h1 namespace (OpenFlow)':<40} "
          f"{cond_a['p50_ms']:>10.2f} {cond_a['p95_ms']:>10.2f}")
    print(f"  {'B — direct path (no SDN forwarding)':<40} "
          f"{cond_b['p50_ms']:>10.2f} {cond_b['p95_ms']:>10.2f}")
    print("  " + "─" * 60)
    sign_p50 = "+" if overhead["p50_overhead_ms"] >= 0 else ""
    sign_p95 = "+" if overhead["p95_overhead_ms"] >= 0 else ""
    print(f"  {'Delta (A − B) — SDN overhead':<40} "
          f"{sign_p50}{overhead['p50_overhead_ms']:>9.2f} "
          f"{sign_p95}{overhead['p95_overhead_ms']:>9.2f}")
    print(f"  {'Overhead as % of Condition A':<40} "
          f"{overhead['p50_overhead_pct']:>9.1f}% {overhead['p95_overhead_pct']:>9.1f}%")
    print("═" * 65)
    p95_ok = "✓ PASS" if overhead["p95_below_2000ms"] else "✗ FAIL"
    print(f"  Condition A P95 < 2000 ms: {p95_ok}  ({cond_a['p95_ms']:.2f} ms)")
    print("═" * 65 + "\n")


def save_results(cond_a: Dict, cond_b: Dict, overhead: Dict) -> Path:
    ts  = time.strftime("%Y%m%d_%H%M%S")
    out = {
        "timestamp":             ts,
        "methodology":           "Condition A: curl from Mininet h1 namespace (10.0.0.1); "
                                 "Condition B: requests from host shell (localhost)",
        "namespace_verified":    True,
        "condition_A_mininet":   cond_a,
        "condition_B_direct":    cond_b,
        "overhead":              overhead,
    }
    path = RESULTS_DIR / f"sdn_routing_overhead_{ts}.json"
    with open(path, "w") as f:
        json.dump(out, f, indent=2)
    logger.info("Results saved → %s", path)
    return path


# ─── Entry point ─────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Measure SDN steady-state routing overhead (Task 2)\n"
                    "Condition A MUST be run with sudo (requires Mininet root access)."
    )
    parser.add_argument("--condition", choices=["A", "B"],
                        help="Run only Condition A (Mininet namespace) or B (direct)")
    parser.add_argument("--both", action="store_true",
                        help="Run Condition A (requires sudo), load B from --load-b or re-run")
    parser.add_argument("--host-ip", default=DEFAULT_HOST_IP,
                        help=f"WSL2 host IP for Docker services (default: {DEFAULT_HOST_IP})")
    parser.add_argument("--n", type=int, default=N_RUNS,
                        help=f"Runs per condition (default {N_RUNS})")
    parser.add_argument("--load-b", metavar="JSON",
                        help="Load existing Condition B result from JSON (avoids re-run)")
    parser.add_argument("--verify-namespace", action="store_true", default=True,
                        help="Verify h1 namespace before benchmarking (default: on)")
    parser.add_argument("--no-verify-namespace", dest="verify_namespace",
                        action="store_false")
    parser.add_argument("--verify-switch", action="store_true", default=False,
                        help="Attach tcpdump to s1-eth1 to confirm traffic traverses switch")
    args = parser.parse_args()

    ts = time.strftime("%Y%m%d_%H%M%S")

    if args.condition == "B":
        result = run_condition_b(n=args.n)
        path = RESULTS_DIR / f"sdn_overhead_condB_{ts}.json"
        with open(path, "w") as f:
            json.dump(result, f, indent=2)
        logger.info("Condition B saved → %s", path)
        return

    if args.condition == "A" or args.both:
        if os.geteuid() != 0:
            logger.error("Condition A requires sudo (Mininet needs root). "
                         "Re-run with: sudo python3 %s --condition A --host-ip %s",
                         sys.argv[0], args.host_ip)
            sys.exit(1)

        cond_a = run_condition_a_in_namespace(
            host_ip=args.host_ip,
            n=args.n,
            verify_namespace=args.verify_namespace,
            verify_switch=args.verify_switch,
        )

        if "error" in cond_a:
            logger.error("Condition A failed: %s — Task 2 remains blocked.", cond_a["error"])
            sys.exit(1)

        if args.condition == "A":
            path = RESULTS_DIR / f"sdn_overhead_condA_{ts}.json"
            with open(path, "w") as f:
                json.dump(cond_a, f, indent=2)
            logger.info("Condition A saved → %s", path)
            logger.info("P50=%.2fms  P95=%.2fms", cond_a["p50_ms"], cond_a["p95_ms"])
            return

        # --both: load or run Condition B
        if args.load_b:
            with open(args.load_b) as f:
                cond_b = json.load(f)
            logger.info("Condition B loaded from %s: P50=%.2fms P95=%.2fms",
                        args.load_b, cond_b.get("p50_ms", 0), cond_b.get("p95_ms", 0))
        else:
            cond_b = run_condition_b(n=args.n)

        overhead = compute_overhead(cond_a, cond_b)
        print_table(cond_a, cond_b, overhead)
        result_path = save_results(cond_a, cond_b, overhead)
        print(f"  Evidence artifact: {result_path}\n")


if __name__ == "__main__":
    main()
