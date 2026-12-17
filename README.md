# XAI Audit Ledger

**SDN-Enforced Tamper-Evident Explainability Pipeline for Financial AI.**

This repository contains the code, tests, dataset-download scripts, trained models and
evaluation artifacts for a research prototype that makes per-inference explanations
auditable and tamper-evident. Every fraud prediction is accompanied by a SHAP
explanation; the explanation payload is hashed, stored on IPFS and anchored in a
write-once Ethereum smart-contract audit ledger. Blockchain audit state (integrity
failures, model-provenance mismatches, high fraud scores) then drives OpenFlow
enforcement rules in an SDN controller, closing a cross-layer feedback loop between
AI explainability and network security policy.

## Architecture

Three cooperating modules:

- **Module A — ML + XAI backend** (`backend/`): FastAPI service wrapping an
  XGBoost (isotonic-calibrated) + LogisticRegression soft-vote ensemble trained on
  the IEEE-CIS Fraud Detection dataset (211 engineered features from
  `train_transaction.csv` only; 590,540 rows; stratified 64/16/20 split,
  `random_state=42`; median imputation; no rows dropped). SHAP TreeExplainer produces
  the primary explanation; LIME is used as a secondary stress-test surrogate only.
  A South German Credit (SGC) XGBoost model provides multi-dataset validation through
  the same pipeline.
- **Module B — tamper-evident audit ledger** (`contracts/`, IPFS): the audit payload
  (schema v2.0.0 — 14 required + 2 optional fields, see `docs/schema.md`) is stored
  on IPFS (content-addressed) and its SHA-256 payload hash is recorded by the
  `AuditLedger` Solidity contract (write-once records, model-provenance registry,
  `verifyIntegrity()`). `backend/web3_client/` and `backend/ipfs_client/` implement the
  integrations.
- **Module C — SDN enforcement** (`sdn/`): a Ryu OpenFlow 1.3 controller applying
  static policies (API whitelist, IPFS write protection, blockchain rate limiting) and
  dynamic rules (`block_host` / `quarantine_host`) triggered by Module A/B audit state,
  on a 3-switch/6-host Mininet topology.

The full payload schema, data flow, contract interface and SDN policy table are in
`docs/architecture.md`; diagrams rendered from code live in `figures/`.

## Headline results

All numbers below are the committed artifacts' values — see `results/README.md` for
the artifact → experiment → script map.

| Metric | Value | Evidence |
|--------|-------|----------|
| IEEE-CIS AUC-ROC | 0.9524 (95% CI 0.9484–0.9560) | `results/full_results.json` |
| Average Precision (AP) | 0.7422 | `results/full_results.json` |
| Cost-based F1 | 0.6890 at threshold 0.1667 (C_FP:C_FN = 1:5); F1-optimal 0.7095 | `results/full_results.json` |
| RF baseline | AUC 0.9221 / F1 0.5719 | `results/full_results.json` |
| E2E audit latency (n=500, live stack) | P50 451.1 ms / P95 869.9 ms / P99 1259.6 ms, 0 errors | `results/benchmark_final.json` |
| Gas (Solidity 0.8.24, optimizer 200 runs) | recordExplanation avg 285,591 (n=126, range 282,334–299,446); verifyIntegrity 34,890; registerModelVersion 47,320; deployment 999,340 | `contracts/gas-report.txt` |
| Tamper detection | 100/100 tampered payloads detected, 0/100 false positives | `results/ieee_integrity_results.json`, `results/ieee_adversarial_tamper_set.json` |
| On-chain overwrite rejection | 100/100 duplicate/overwrite attempts rejected | Hardhat suite (`contracts/test/AuditLedger.test.js`) |
| IPFS round-trip integrity | 500/500 valid, 0 failures | `results/benchmark_final.json`, `results/ieee_integrity_results.json` |
| SDN enforcement scenarios S1–S6 | 6/6 passed (packet-capture verified, incl. 62% meter drop in S4) | `results/sdn_pcap_20260818_154546.json` |
| SDN policy installation latency | <4 ms dynamic-enforcement REST round-trip | `docs/evaluation_results.md` |
| SDN steady-state routing overhead | +12.75 ms P50 / +29.37 ms P95 (matched-tool curl, n=500 per condition) | `results/sdn_routing_overhead_curl_rerun.json` |
| SHAP consistency | pairwise L1 divergence 0.0 (50 instances × 10 run-pairs) | `results/shap_lime_stability_20260819_223627.json` |
| LIME surrogate fidelity | R² median 0.9283, IQR [0.9163, 0.9434], n=100 — synthetic fallback model protocol (see note) | same artifact |
| Smart-contract coverage | 100% statements/functions/lines, 95.83% branches (23/24) | `contracts/coverage.json` |
| Python tests | 41 passed (backend suite) + 16 passed (SDN unit suite) | `coverage.xml`; `sdn/test_sdn.py` |
| Solidity tests | 34 passing | `contracts/test/AuditLedger.test.js` |

The LIME R² distribution was measured under the synthetic-fallback protocol recorded
in the stability artifact's `protocol` field, not on the 211-feature production model.
Provenance notes for superseded snapshots (`results/archive/`, `locked_metrics` in the
model config, the stale `features: 226` field) are listed in `results/README.md`;
the deployed model uses **211 features**.

## Requirements

| Layer | Technology | Version |
|-------|-----------|---------|
| ML | XGBoost + LogisticRegression (calibrated soft-vote ensemble) | XGBoost 2.0.3, scikit-learn 1.4.2 |
| XAI | SHAP TreeExplainer (primary), LIME TabularExplainer (secondary) | 0.45.0 / 0.2.0.1 |
| Backend | FastAPI + Python | 3.11 |
| Blockchain | Solidity + Hardhat (local node) | 0.8.24 |
| IPFS | Kubo (go-ipfs) Docker image | v0.27.0 |
| SDN | Ryu controller + OpenFlow | 4.34 / 1.3 |
| Network emulation | Mininet (Linux/WSL2) | 2.3.1 |

Python dependencies are pinned in `backend/requirements.txt`; Node dependencies in
`contracts/package.json` (installed with `npm ci`).

## Quick start

### Docker (full stack)

```bash
cp .env.example .env          # placeholders only; fill CONTRACT_ADDRESS after deploy
docker compose up -d          # IPFS + Hardhat node + contract deployer + backend
curl http://localhost:8000/health
```

`docker-compose.yml` mounts `contracts/` into the Hardhat container and
`backend/ml/models` (read-only) into the backend, so the committed models are used
directly. The deployer service writes `contracts/deployed-address.json` at runtime;
that file is intentionally not committed.

### Manual setup

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
.venv\Scripts\python -m pytest                       # backend suite (41 tests)
.venv\Scripts\python -m pytest sdn\test_sdn.py      # SDN unit suite (16 tests)
```

Linux/macOS:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
python -m pytest
python -m pytest sdn/test_sdn.py
```

Smart contract tests and coverage (Node 20):

```bash
cd contracts
npm ci
npx hardhat test        # 34 tests, prints gas report
npx hardhat coverage    # 100% stmts/funcs/lines, 95.83% branches
```

Offline smoke test of the ML→SHAP→payload→verify→tamper-detect path (no services
needed): `python scripts/evaluation/verify_demo.py`.

## Datasets

See `data/README.md` for full details, licences and attribution.

- **IEEE-CIS Fraud Detection (primary)** — Kaggle competition data, not
  redistributable: accept the competition rules, configure Kaggle credentials, then
  run `pwsh scripts/download_data.ps1` (Windows) or `bash scripts/download_data.sh`
  (Linux) to populate `data/ieee_cis/` (git-ignored). Without it, training scripts
  fall back to synthetic data so every code path stays runnable.
- **UCI South German Credit (secondary)** — CC BY 4.0; the raw files are committed
  under `data/south_german_credit/`, with attribution in `data/ATTRIBUTION.md`.

## Reproduction map

| Experiment | Script | Artifact(s) |
|------------|--------|-------------|
| Model training / evaluation (IEEE-CIS + SGC + ablation) | `scripts/ml/train_ieee_cis.py`, `scripts/ml/ml_evidence.ipynb` | `results/full_results.json`, `results/ieee_ablation_results.json`, `results/sgc_fairness_audit.json`, `backend/ml/models/*` |
| E2E latency benchmark (n=500) | `scripts/evaluation/benchmark.py` (live Docker stack) | `results/benchmark_final.json`, `results/ieee_latency_results.json` |
| Adversarial tamper tests | `scripts/evaluation/adversarial_tests.py` (live stack) | `results/ieee_adversarial_tamper_set.json`, `results/ieee_integrity_results.json` |
| SHAP/LIME stability | `scripts/evaluation/measure_shap_lime_stability.py` | `results/shap_lime_stability_20260819_223627.json` |
| SDN enforcement scenarios S1–S6 | `sdn/pcap_scenarios.py` (Mininet + Ryu) | `results/sdn_pcap_20260818_154546.json` |
| SDN differential test | `sdn/run_differential_test.sh` | JSON written to `results/` at run time |
| SDN routing overhead (conditions A/B) | `scripts/evaluation/benchmark_sdn_overhead.py` | `results/sdn_routing_overhead_curl_rerun.json` (current), `results/sdn_routing_overhead_20260818.json` (superseded, kept for transparency) |
| Throughput/resource overhead | `scripts/evaluation/benchmark.py` (task-4 protocol) | `results/task4_overhead_20260818_000457.json` |
| Contract tests / gas / coverage | `npx hardhat test`, `npx hardhat coverage` in `contracts/` | `contracts/gas-report.txt`, `contracts/coverage.json` |
| Diagrams | `scripts/reporting/generate_diagrams.py` | `figures/*.png` |

## Repository layout

```
backend/        Module A: FastAPI app, ML pipeline, SHAP/LIME explainer,
                IPFS/Web3/Ryu clients, pytest suite, trained models (ml/models)
contracts/      Module B: AuditLedger.sol, Hardhat config/tests/deploy script,
                gas + coverage evidence
sdn/            Module C: Ryu audit controller, Mininet topology, pcap scenarios,
                differential test, SDN unit tests
scripts/        evaluation/ (benchmarks, adversarial tests), ml/ (training,
                dataset loader, evidence notebook), reporting/ (diagrams,
                notebook generator), download_data.(ps1|sh)
data/           dataset instructions; committed UCI South German Credit raw data
results/        evaluation artifacts (+ archive/ superseded snapshots) with README map
figures/        code-generated diagrams (PNG)
docs/           technical documentation (architecture, schema, evaluation results,
                validation matrix, PlantUML sources)
```

## Known limitations

- Blockchain evidence uses a **local Hardhat node**; no public-testnet/mainnet
  deployment is included.
- IPFS evidence uses a **single local Kubo node**; multi-node pinning was not
  benchmarked.
- SDN evaluation runs on an **emulated Mininet topology** (WSL2/Linux); raw `.pcap`
  files and the OVS meter burst test require a bare-metal Mininet rerun — the
  committed JSON artifacts record the scenario outcomes.
- Cost-based F1 (0.6890) remains below the 0.75 aspiration under the 3.5% fraud-rate
  imbalance; the pipeline is framed as a risk-ranker with AP as the primary ranking
  metric.
- LIME surrogate fidelity was measured on the synthetic fallback model protocol, not
  the 211-feature production model.
- The dynamic-enforcement latency figure (<4 ms) is a REST round-trip measurement;
  full first-packet data-plane latency is larger (see `docs/evaluation_results.md`).

## Licence

MIT — see `LICENSE`. The South German Credit data files under `data/south_german_credit/`
are CC BY 4.0 and keep that licence (attribution in `data/ATTRIBUTION.md`); the
IEEE-CIS dataset is not redistributed.

## Citation

See `CITATION.cff`. Please cite the software as:

> Koirala, B., Subedi, A., Tvaaritha, D., A, N., Om, O., N, P., & R, A. S. (2026).
> *XAI Audit Ledger: SDN-Enforced Tamper-Evident Explainability Pipeline for Financial
> AI* (Version 1.0.0). GitHub. https://github.com/devlopkoirala/xai-audit-ledger

## Contact

priyanka.n@vit.ac.in
