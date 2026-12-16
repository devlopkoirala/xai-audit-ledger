# Audit Payload Schema — Version 2.0.0

> **Changelog**
> - v1.0.0 — initial schema (prediction, shap_values, model_version, payload_hash)
> - v2.0.0 — added model provenance (`model_hash`, `explainer_version`,
>   `dataset_snapshot_id`), secondary explanation (`lime_values`),
>   SDN enforcement state (`sdn_enforcement_outcome`), `fraud_score`,
>   `schema_version` field for forward compatibility.

---

## 1. JSON Payload Structure

```json
{
  "schema_version":          "2.0.0",
  "inference_id":            "550e8400-e29b-41d4-a716-446655440000",
  "timestamp":               "2025-09-01T10:30:00.000000+00:00",
  "input_features_hash":     "a3f2b1c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0b1c2d3e4f5a6b7c8d9e0f1a2",
  "shap_values": {
    "TransactionAmt":        0.1823,
    "card1":                -0.0512,
    "C1":                    0.0089,
    "V95":                   0.3421
  },
  "lime_values": {
    "TransactionAmt":        0.1701,
    "card1":                -0.0489,
    "C1":                    0.0072,
    "V95":                   0.3198
  },
  "prediction":              1,
  "fraud_score":             0.872341,
  "prediction_proba":        0.872341,
  "model_version":           "1.0.0",
  "model_hash":              "b4e3f2a1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b7c6d5e4f3",
  "explainer_version":       "shap-0.45.0",
  "dataset_snapshot_id":     "ieee_cis_train_2025-09-01",
  "uploader_address":        "0x742d35Cc6634C0532925a3b8D4C9dA2c4B5E6F7",
  "sdn_enforcement_outcome": "quarantined",
  "payload_hash":            "f1e2d3c4b5a6978869504132241516070809aabbccddeeff0011223344556677"
}
```

---

## 2. Field Reference

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `schema_version` | string | yes | Payload schema version. Must be `"2.0.0"` for this revision. |
| `inference_id` | UUID string | yes | RFC-4122 UUID uniquely identifying this inference run. Used as the on-chain key. |
| `timestamp` | ISO-8601 UTC string | yes | Inference wall-clock time. Includes timezone offset (`+00:00`). |
| `input_features_hash` | hex-64 | yes | SHA-256 of `json.dumps(features, sort_keys=True)`. Binds inputs to the explanation. |
| `shap_values` | object | yes | SHAP TreeExplainer attributions, one float per feature. Primary explanation method. |
| `lime_values` | object | no | LIME LimeTabularExplainer attributions, one float per feature. Secondary method for cross-method consistency check. Omitted if `include_lime=false`. |
| `prediction` | integer (0 or 1) | yes | Binary fraud/default decision. `1` = fraud / high-risk. |
| `fraud_score` | float [0, 1] | yes | Raw predicted probability of the positive class. Six decimal places. |
| `prediction_proba` | float [0, 1] | yes | Alias for `fraud_score`; retained for backwards compatibility. |
| `model_version` | string | yes | Semantic version of the deployed model (e.g. `"1.0.0"`). |
| `model_hash` | hex-64 | yes | SHA-256 of the serialised model file (`model.joblib`). Enables provenance verification: anyone holding the model file can independently confirm the hash. |
| `explainer_version` | string | yes | XAI library name and version (e.g. `"shap-0.45.0"`). Allows explanation reproducibility checks. |
| `dataset_snapshot_id` | string | yes | Identifier of the training dataset snapshot (e.g. `"ieee_cis_train_2025-09-01"` or `"synthetic-v1"`). |
| `uploader_address` | Ethereum address | yes | EOA or smart-contract address that submitted the on-chain record. Used for non-repudiation. |
| `sdn_enforcement_outcome` | string | no | Result of SDN policy enforcement triggered by this inference. Values: `"quarantined"`, `"blocked"`, `"below_threshold"`, or absent if no enforcement action was taken. |
| `payload_hash` | hex-64 | yes | SHA-256 of the serialised payload **excluding** the `payload_hash` field itself. This is the value stored on-chain and compared by `verifyIntegrity()`. |

---

## 3. Hash Computation (reference implementation)

```python
import hashlib, json

# 1. Input features hash (computed before inference)
input_features_hash = hashlib.sha256(
    json.dumps(features, sort_keys=True).encode()
).hexdigest()

# 2. Build payload (all fields except payload_hash)
payload = {
    "schema_version":      "2.0.0",
    "inference_id":        inference_id,
    "timestamp":           timestamp_utc_iso,
    "input_features_hash": input_features_hash,
    "shap_values":         shap_values,
    "prediction":          prediction,
    "fraud_score":         round(proba, 6),
    "prediction_proba":    proba,
    "model_version":       model_version,
    "model_hash":          model_hash,
    "explainer_version":   explainer_version,
    "dataset_snapshot_id": dataset_snapshot_id,
    "uploader_address":    uploader_address,
    # optional:
    # "lime_values": lime_values,
    # "sdn_enforcement_outcome": sdn_outcome,
}

# 3. Compute payload hash (always last)
payload["payload_hash"] = hashlib.sha256(
    json.dumps(payload, sort_keys=True).encode()
).hexdigest()
```

**Canonical serialisation**: `json.dumps(payload, sort_keys=True)` with no extra whitespace ensures the hash is byte-for-byte reproducible across platforms. The `sort_keys=True` argument is mandatory.

---

## 4. On-Chain Storage (AuditLedger.sol v2)

```
Blockchain storage (mapping: inferenceId → AuditRecord):
  cid               (string)   — IPFS CID of the full v2.0.0 payload
  payloadHash       (bytes32)  — SHA-256 of the payload (from field above)
  modelVersion      (string)   — matches payload.model_version
  modelHash         (bytes32)  — matches payload.model_hash
  explainerVersion  (string)   — matches payload.explainer_version
  timestamp         (uint256)  — block.timestamp at recording
  recorder          (address)  — msg.sender
  integrityVerified (bool)     — set to true after successful verifyIntegrity()
```

The on-chain record stores only the **hash** of the explanation (not the raw values). The full explanation is stored off-chain in IPFS and is retrievable via the CID. This hybrid design keeps on-chain gas costs bounded while ensuring the off-chain payload is cryptographically anchored.

### recordExplanation() signature (v2)

```solidity
function recordExplanation(
    string  calldata inferenceId,
    string  calldata cid,
    bytes32          payloadHash,
    string  calldata modelVersion,
    bytes32          modelHash,
    string  calldata explainerVersion
) external;
```

---

## 5. Integrity Verification Flow

```
Auditor requests: GET /api/v1/audit/{inferenceId}
or:               POST /api/v1/verify  {"inference_id": "..."}

Step 1  blockchain.getAuditRecord(inferenceId)
        → {cid, payloadHash, modelVersion, modelHash, ...}

Step 2  ipfs.retrieve(cid)
        → raw JSON payload bytes

Step 3  Recompute SHA-256(payload — exclude payload_hash field)

Step 4  Compare recomputed hash with storedPayloadHash
        → is_valid: true / false

Step 5  [if is_valid=false]
        → SDN controller POST /policy/block_host
        → dynamic OpenFlow DROP rule installed at switch level
```

---

## 6. Model Provenance Registry (on-chain)

```solidity
// Separate provenance log for model versions
function registerModelVersion(
    string  calldata modelVersion,
    bytes32          modelHash
) external;   // onlyOwner

function getModelHash(string calldata modelVersion)
    external view returns (bytes32);
```

A regulator can independently verify that the `model_hash` stored in an audit record matches the registered hash for that `model_version`, and independently hash the model file they hold to confirm the chain of custody.

---

## 7. IPFS Storage Notes

- Payload is serialised with `json.dumps(payload, sort_keys=True, separators=(",", ":"))` before upload to guarantee content-addressable determinism.
- The CID returned by `ipfs add` is a function of the content bytes; changing any field changes the CID.
- Optional Pinata remote pinning (`PINATA_API_KEY` env var) strengthens decentralisation claims for the paper.

---

## 8. SDN Policy State

The optional `sdn_enforcement_outcome` field records what network enforcement action, if any, was taken in response to this inference. This enables post-hoc audit of enforcement decisions alongside the AI explanation, closing the traceability loop required by GDPR Article 22 and EU AI Act Article 13.

| Value | Meaning |
|-------|---------|
| `"quarantined"` | Host blocked because `fraud_score ≥ FRAUD_QUARANTINE_THRESHOLD` |
| `"blocked"` | Host blocked because `verifyIntegrity()` returned `false` |
| `"below_threshold"` | SDN checked but fraud score below quarantine threshold |
| absent | No SDN enforcement attempted for this inference |
