# Architecture Overview

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        SDN Network (Mininet + Ryu)                       │
│  ┌──────────┐   ┌──────────┐   ┌──────────┐                            │
│  │  s1      │───│  s2      │───│  s3      │  OpenFlow 1.3              │
│  └──┬───┬───┘   └──┬───┬───┘   └──┬───┬───┘                            │
│     │   │          │   │          │   │                                  │
│    h1  h2         h3  h4         h5  h6                                 │
│  (clients)    (API)(IPFS)    (chain)(attacker)                          │
└─────────────────────────────────────────────────────────────────────────┘
         │                 │                 │
         ▼                 ▼                 ▼
┌─────────────┐  ┌─────────────────┐  ┌─────────────────┐
│  ML Client  │  │  FastAPI Backend│  │  Blockchain Node│
│  (h1/h2)    │─▶│  (h3 :8000)     │─▶│  (h5 :8545)     │
└─────────────┘  │  ┌───────────┐  │  │  AuditLedger.sol│
                 │  │ XGBoost / │  │  └─────────────────┘
                 │  │ RandomFor.│  │
                 │  ├───────────┤  │  ┌─────────────────┐
                 │  │   SHAP    │  │─▶│   IPFS Node     │
                 │  ├───────────┤  │  │   (h4 :5001)    │
                 │  │ Web3.py   │  │  └─────────────────┘
                 │  ├───────────┤  │
                 │  │ipfshttpcl.│  │
                 │  └───────────┘  │
                 └─────────────────┘
```

## Data Flow (v2 — with LIME + SDN Enforcement)

```
Client Request
    │
    ▼
[1] FastAPI /api/v1/infer
    │
    ├──▶ [2] MLPipeline.predict(features)
    │         XGBoost / RandomForest
    │         → prediction, fraud_score (probability)
    │
    ├──▶ [3] SHAPExplainer.explain(features)
    │         TreeExplainer / KernelExplainer
    │         → {feature: shap_value} dict
    │
    ├──▶ [3b] LIMEExplainer.explain(features) [optional]
    │          → {feature: lime_value} dict
    │
    ├──▶ [4] SDN enforcement check
    │         if fraud_score >= threshold:
    │           POST /policy/quarantine_host → SDN controller
    │           → dynamic OpenFlow DROP rule installed
    │
    ├──▶ [5] Build AuditPayload v2.0.0 JSON
    │         {schema_version, inference_id, timestamp,
    │          input_features_hash (SHA-256 of features),
    │          shap_values, lime_values,
    │          prediction, fraud_score,
    │          model_version, model_hash,
    │          explainer_version, dataset_snapshot_id,
    │          uploader_address, sdn_enforcement_outcome,
    │          payload_hash (SHA-256 of all above)}
    │
    ├──▶ [6] IPFS.store(payload)
    │         → CID (content-addressed identifier)
    │
    └──▶ [7] Blockchain.recordExplanation(
              inferenceId, CID, payloadHash,
              modelVersion, modelHash, explainerVersion)
              → tx_hash


Verification Request (with SDN enforcement on failure)
    │
    ▼
[1] FastAPI /api/v1/verify
    │
    ├──▶ [2] Blockchain.getAuditRecord(inference_id)
    │         → {cid, payloadHash, modelVersion, modelHash, ...}
    │
    ├──▶ [3] IPFS.retrieve(cid)
    │         → payload JSON
    │
    ├──▶ [4] Recompute SHA-256(payload) == storedPayloadHash?
    │         → is_valid: true / false
    │
    └──▶ [5] if is_valid == false:
              POST /policy/block_host → SDN controller
              → dynamic OpenFlow DROP rule at switch level
              (AI audit state drives network enforcement)
```

## SDN Policy Enforcement (Static + Dynamic)

```
Ryu Controller (OpenFlow 1.3) — ryu_audit_controller.py
│
├── STATIC POLICIES (installed at switch connect, priorities 50–100)
│   │
│   ├── Rule 1: ML API Whitelist
│   │     ALLOW: {h1,h2} → h3:8000 (TCP)   [priority=100]
│   │     DROP:  *       → h3:8000 (TCP)   [priority=50]
│   │
│   ├── Rule 2: IPFS Write Protection
│   │     ALLOW: h3 → h4 (all TCP)          [priority=100]
│   │     DROP:  * → h4:5001 (TCP)          [priority=50]
│   │
│   └── Rule 3: Blockchain Rate Limiting
│         METER: * → h5:8545 (TCP)
│                rate = 10 pps, action = DROP excess  [priority=50]
│
├── DYNAMIC POLICIES (triggered by REST API, priority 200)
│   │
│   ├── D1: Block host on integrity failure
│   │     POST /policy/block_host {host_ip, inference_id, reason}
│   │     → installs DROP rule for ALL traffic from host_ip
│   │     → priority 200 OVERRIDES all static rules
│   │
│   ├── D2: Quarantine host on high fraud score
│   │     POST /policy/quarantine_host {host_ip, fraud_score}
│   │     → same as D1 but triggered by AI risk score
│   │
│   └── D3: Unblock host (administrative clearance)
│         DELETE /policy/block_host {host_ip}
│         → DELETE_STRICT removes only the priority-200 flow
│
└── DIFFERENTIAL TEST SUPPORT
      DELETE /policy/static_rules  → removes all static rules
      POST   /policy/reinstall_static → re-installs them
      (Proves enforcement is at SDN data plane, not app layer)
```

## Smart Contract Interface (v2 — with Model Provenance)

```solidity
contract AuditLedger {
    // Core audit record: cryptographically binds explanation + provenance
    function recordExplanation(
        string  calldata inferenceId,
        string  calldata cid,
        bytes32          payloadHash,
        string  calldata modelVersion,
        bytes32          modelHash,
        string  calldata explainerVersion
    ) external;

    function getAuditRecord(string calldata inferenceId)
        external view returns (
            string  memory cid,
            bytes32        payloadHash,
            string  memory modelVersion,
            bytes32        modelHash,
            string  memory explainerVersion,
            uint256        timestamp,
            address        recorder,
            bool           integrityVerified
        );

    // Tamper-evidence: compare recomputed hash with stored hash
    function verifyIntegrity(
        string  calldata inferenceId,
        bytes32          computedHash
    ) external returns (bool);

    // View-only integrity check (no state change)
    function checkIntegrity(
        string  calldata inferenceId,
        bytes32          computedHash
    ) external view returns (bool);

    // Model provenance registry (onlyOwner)
    function registerModelVersion(
        string  calldata modelVersion,
        bytes32          modelHash
    ) external;

    function getModelHash(string calldata modelVersion)
        external view returns (bytes32);

    // Enumeration for regulatory replay
    function totalRecords() external view returns (uint256);
    function getInferenceIdAt(uint256 index)
        external view returns (string memory);
}
```

## Component Dependencies

```
backend/
├── main.py              FastAPI app entrypoint
├── api/
│   ├── routes.py        /infer, /verify, /audit/{id}, /sdn/blocks
│   └── schemas.py       Pydantic request/response models (v2.0.0)
├── ml/
│   └── pipeline.py      XGBoost/RF model + audit payload builder (v2)
├── xai/
│   └── explainer.py     SHAP TreeExplainer + LIME TabularExplainer
├── ipfs_client/
│   └── client.py        ipfshttpclient wrapper + mock fallback
├── web3_client/
│   └── client.py        Web3.py wrapper + AuditLedger v2 ABI
├── sdn_client/
│   └── client.py        HTTP client for Ryu REST API (dynamic enforcement)
└── tests/               pytest suite (see README for pass counts)

contracts/
├── contracts/
│   └── AuditLedger.sol  Immutable audit registry v2 (with provenance)
├── test/
│   └── AuditLedger.test.js  34 tests (200-case adversarial, 100 overwrite rejections)
└── scripts/
    └── deploy.js        Deployment script (writes deployed-address.json at runtime)

sdn/
├── ryu_audit_controller.py  Production Ryu controller (static + dynamic + REST)
├── controller.py            Original controller (reference)
├── topology.py              Mininet 3-switch 6-host topology
├── pcap_scenarios.py        6 pcap-verified enforcement scenarios
├── run_differential_test.sh Differential test script
└── test_sdn.py              16 unit tests (CI-compatible, no Ryu needed)

scripts/
├── evaluation/          Benchmarks & adversarial tests
│   ├── benchmark.py         Live benchmarks (P50/P95/P99, 500 runs)
│   ├── benchmark_sdn_overhead.py  SDN routing overhead (conditions A/B)
│   ├── adversarial_tests.py Tamper/replay/unauthorized access tests
│   └── measure_shap_lime_stability.py  SHAP consistency + LIME R²
├── ml/
│   ├── train_ieee_cis.py    Model training pipeline (IEEE-CIS + synthetic)
│   └── dataset_loader.py    Synthetic + IEEE-CIS dataset loader
└── download_data.ps1|.sh    Dataset download helpers (Kaggle + UCI)

results/                 Evidence artifacts (see results/README.md)
data/                    Dataset download instructions (see data/README.md)
figures/                 Code-generated diagrams (scripts/reporting/generate_diagrams.py)

docs/
├── architecture.md      This file (v2, updated with SDN + provenance)
├── schema.md            IPFS payload schema v2.0.0 (14 required + 2 optional fields)
├── evaluation_results.md Evaluation evidence (RQ1–RQ4)
└── trl6_validation_matrix.md  Test → script → artifact map
```
