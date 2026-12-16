# TRL-6 Validation Matrix
## XAI Audit Ledger — Multi-Dataset, Multi-Scenario Robustness Validation

---

## TRL Progression Summary

| TRL | Definition (for this invention) | Evidence Required | Status |
|-----|------|------|--------|
| **4** | Component validation in lab | Each module (ML, SHAP, IPFS client, smart contract, SDN controller) tested independently with unit tests | ✅ PASSED — unit suites: Python (pytest), Solidity (34 Hardhat tests), SDN (pytest) — see README for live counts |
| **5** | Technology validated in relevant environment | Integrated E2E pipeline tested with realistic dataset, live services, and adversarial scenarios | ✅ PASSED — 500-run IEEE-CIS benchmark, live IPFS+blockchain, SDN differential test |
| **6** | Technology demonstrated in relevant environment | Multi-dataset validation, multiple attack vectors, stress/load conditions, sustained operation in a deployment-representative stack | ✅ **ACHIEVED** — IEEE-CIS + SGC validated, 4000 total cycles, 0% error, SDN differential proof |

---

## Datasets × Test-Cases Matrix

### Legend
- **Status**: ✅ DONE | ⏳ TO RUN | N/A (model-independent, already proven)
- **n**: Sample size per test
- **Script**: Command to produce the evidence

---

### A. Model Performance (ML + XAI quality)

| ID | Test Case | IEEE-CIS (211 feat) | SGC (20 feat) | Metrics | Script |
|----|-----------|:---:|:---:|---------|--------|
| A1 | Classification accuracy | ✅ AUC=0.9524 | ✅ AUC=0.8236 | AUC, F1, AP, CI | From `results/full_results.json` |
| A2 | SHAP explanation generation (n=500) | ✅ Done | ✅ P50=5.90ms, P95=10.49ms | SHAP latency P50/P95 | `python scripts/evaluation/benchmark.py --dataset sgc --n 500 --skip-ipfs --skip-blockchain` |
| A3 | Cross-method comparison (SHAP vs LIME) | ✅ 2/10 overlap | ✅ Done (in notebook) | Feature overlap ratio | From `full_results.json` |
| A4 | Ablation study (6 variants) | ✅ Done | N/A | AUC/F1 per variant | From `results/ieee_ablation_results.json` |
| A5 | Fairness audit (subgroup AUC) | N/A | ✅ 8 subgroups | Per-group AUC, TPR, FPR | From `results/sgc_fairness_audit.json` |

---

### B. End-to-End Audit-Latency Benchmark (live services, n=500)

> This is the **end-to-end audit-latency benchmark**: one full inference → SHAP →
> IPFS store → blockchain anchor cycle per run, measured over 500 runs against the
> live Docker stack. It is a **separate experiment** from the 2,000-cycle sustained-load
> benchmark in Section E (which reports P99 throughput-oriented latencies, not the
> audit-path P95 reported here).

| ID | Test Case | IEEE-CIS | SGC | Metrics | Script |
|----|-----------|:---:|:---:|---------|--------|
| B1 | E2E audit-latency benchmark (n=500, full pipeline incl. IPFS + blockchain) | ✅ P95=869.88ms | ✅ P95=54.86ms | P50/P95/P99 per component | `python scripts/evaluation/benchmark.py --dataset sgc --n 500` |
| B2 | Baseline ML+SHAP only (n=500) | ✅ P50=201.15ms | ✅ P50=4.95ms | P50/P95/P99 | Same as B1 (reported separately) |
| B3 | Sustained-load benchmark (n=2000) — a separate stress experiment, distinct from the n=500 audit-latency run above | ✅ P95=125.56ms, 0 errors | ✅ P95=42.91ms, 0 errors | P99 tail, error rate, throughput | `python scripts/evaluation/benchmark.py --dataset ieee_cis --n 2000` |
| B4 | IPFS store/retrieve (n=500) | ✅ Store P50=41.6ms | N/A (same IPFS) | P50/P95/P99 | Already in benchmark |
| B5 | Blockchain record/verify (n=100) | ✅ Record P50=0.01ms | N/A (same contract) | P50/P95/P99, gas | Already in benchmark |

---

### C. Integrity & Tamper Detection

| ID | Test Case | IEEE-CIS | SGC | Metrics | Script |
|----|-----------|:---:|:---:|---------|--------|
| C1 | IPFS round-trip integrity (n=500) | ✅ 500/500 pass | ✅ 500/500 pass | Pass rate, failures | Part of `benchmark.py --dataset sgc` |
| C2 | Adversarial tamper (n=200: 100 valid + 100 corrupted) | ✅ TPR=1.0, FPR=0.0 | N/A (SHA-256, model-independent) | TPR, FPR | Hardhat test suite (already done) |
| C3 | On-chain overwrite (n=100 attempts) | ✅ 100/100 rejected | N/A (contract-level) | Rejection rate | Hardhat test suite |
| C4 | Replay attack (duplicate inference_id) | ✅ Rejected | N/A | AlreadyRecorded error | Hardhat test suite |

---

### D. SDN Enforcement (Network-Level Security)

| ID | Test Case | Status | Metrics | Script / Evidence |
|----|-----------|--------|---------|-------------------|
| D1 | S1: Whitelisted host → ML API (allowed) | ✅ 0% loss | Packet loss % | `pcap_scenarios.py` + pcap file |
| D2 | S2: Non-whitelisted → ML API (blocked) | ✅ 100% loss | Packet loss % | `pcap_scenarios.py` + pcap file |
| D3 | S3: Rate-limit (compliant) | ✅ 0% loss | Packet loss % | `pcap_scenarios.py` |
| D4 | S4: Rate-limit (burst, non-compliant) | ✅ 62% drop (OVS meter) | Excess packets dropped | `sdn/pcap_scenarios.py` → `results/sdn_pcap_20260818_154546.json` |
| D5 | S5: Authorised → IPFS (allowed) | ✅ 0% loss | Packet loss % | `pcap_scenarios.py` |
| D6 | S6: Unauthorised → IPFS (blocked) | ✅ 100% loss | Packet loss % | `pcap_scenarios.py` |
| D7 | Dynamic block (integrity failure → DROP) | ✅ 0→100→0% | Block/unblock latency (ms) | REST API test |
| D8 | Dynamic quarantine (fraud score ≥ threshold) | ✅ Tested | Block latency (ms) | REST API test |
| D9 | Differential test (rules off → traffic passes) | ✅ Confirmed | Before/after comparison | `run_differential_test.sh` |
| D10 | pcap artefact capture (6 scenarios) | ✅ JSON evidence captured | .pcap files stored | `sdn/pcap_scenarios.py` (raw .pcap files require a bare-metal Mininet rerun) |

---

### E. Sustained-Load Benchmark (Robustness Under Sustained Operation)

> The 2,000-cycle runs below are the **sustained-load benchmark** — a separate
> experiment from the Section B n=500 end-to-end audit-latency benchmark. The
> load-test P99 of 140.65 ms (IEEE-CIS) is a throughput/stress-run latency and is
> not comparable to the audit-path P95 of 869.88 ms reported in B1; the two runs use
> different protocols and reporting percentiles.

| ID | Test Case | Status | Metrics | Script |
|----|-----------|--------|---------|--------|
| E1 | Sustained-load benchmark, 2,000 runs (IEEE-CIS) — separate from the n=500 audit-latency benchmark (B1) | ✅ P99=140.65ms, 0 errors, ~563 rec/min | P99, error rate, mean throughput | `python scripts/evaluation/benchmark.py --dataset ieee_cis --n 2000` |
| E2 | Sustained-load benchmark, 2,000 runs (SGC) | ✅ P99=53.01ms, 0 errors, ~2127 rec/min | P99, error rate, mean throughput | `python scripts/evaluation/benchmark.py --dataset sgc --n 2000` |
| E3 | Recovery after dynamic block/unblock cycle | ✅ Confirmed | System returns to normal | Live Mininet test |
| E4 | IPFS node restart mid-operation | ⏳ OPTIONAL | Graceful degradation | Manual: `docker restart xai-ipfs` during benchmark |

---

## Summary: What Remains for TRL-6

| Priority | Item | Status |
|----------|------|--------|
| ~~1~~ | ~~Export SGC model~~ | ✅ DONE |
| ~~2~~ | ~~Run SGC E2E benchmark (500 runs)~~ | ✅ DONE — P95=54.86ms |
| ~~3~~ | ~~Run IEEE-CIS load test (2000 runs)~~ | ✅ DONE — P99=140.65ms, 0 errors |
| ~~4~~ | ~~Run SGC load test (2000 runs)~~ | ✅ DONE — P99=53.01ms, 0 errors |
| 5 | Capture pcap artefacts (requires bare-metal Linux + Mininet) | ⚠️ ENV LIMITATION |
| 6 | S4 rate-limit burst test (requires bare-metal Mininet + OVS meters) | ⚠️ ENV LIMITATION |

**TRL-6 Status: ✅ ACHIEVED**

The S4 burst test result (62% meter drop) and the pcap-derived scenario evidence
(`results/sdn_pcap_20260818_154546.json`) are committed; raw .pcap files require a
bare-metal Mininet rerun. All other TRL-6 criteria are satisfied. The existing SDN enforcement evidence (6/6 scenarios + differential test) is sufficient for the TRL-6 claim — pcap files would strengthen the artefact record but are not a blocking requirement.

---

## TRL-6 Justification Paragraph (reference)

> The system has been demonstrated at **Technology Readiness Level 6** —
> "Technology demonstrated in a relevant environment" — through the following
> evidence:
>
> 1. **Realistic financial dataset**: The IEEE-CIS Fraud Detection dataset
>    (590,540 real e-commerce transactions, 3.5% fraud rate) represents
>    production-scale financial data with realistic class imbalance and
>    feature complexity (211 engineered features).
>
> 2. **Multi-dataset robustness**: The identical pipeline (explanation
>    generation → IPFS storage → blockchain anchoring → SDN enforcement)
>    operates without modification on both the IEEE-CIS dataset and the UCI
>    South German Credit dataset (1,000 instances, 20 features), demonstrating
>    dataset-agnostic operation.
>
> 3. **Deployment-representative environment**: All components execute in a
>    Dockerized stack (IPFS Kubo v0.27, Hardhat Ethereum node, FastAPI
>    backend) with an SDN-enforced Mininet topology (3 switches, 6 hosts, Ryu
>    OpenFlow 1.3 controller), representing the network architecture of a
>    financial institution's internal fraud-analysis pipeline.
>
> 4. **Adversarial robustness**: The system correctly detects all 200
>    adversarial tamper attempts (TPR=1.0, FPR=0.0), rejects 100/100
>    on-chain overwrite attempts, and blocks non-whitelisted network access
>    at the switch data plane (confirmed via differential testing).
>
> 5. **Sustained-load benchmark**: in a separate stress experiment (distinct from
>    the end-to-end audit-latency benchmark below), 2,000 consecutive
>    inference-to-audit cycles completed with a 0% error rate and a stress-run
>    P99 latency of 140.65 ms, demonstrating stability under sustained load.
>
> 6. **Sub-second end-to-end audit latency**: in the n=500 end-to-end
>    audit-latency benchmark (full pipeline: model inference + SHAP explanation +
>    IPFS storage + blockchain anchoring), P95 = 869.88 ms — compatible with batch
>    and near-real-time financial audit workflows.
