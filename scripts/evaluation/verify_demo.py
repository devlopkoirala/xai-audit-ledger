"""Quick smoke-test — verifies all 5 demo acts work without pauses."""
import warnings, sys, os, hashlib, json
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

from backend.ml.pipeline import MLPipeline
from backend.xai.explainer import SHAPExplainer

p = MLPipeline()
FULL_TX = {f: 0.0 for f in p.feature_names}
FULL_TX["TransactionAmt"] = 48500.0
FULL_TX["card1"] = 9500.0
FULL_TX["C1"] = 4.0
FULL_TX["C2"] = 3.0

# ACT 1
pred, score = p.predict(FULL_TX)
assert pred in (0, 1), "prediction not binary"
assert 0.0 <= score <= 1.0, "score out of range"
print(f"ACT 1  OK  prediction={pred}  score={score:.4f}")

# ACT 2
e = SHAPExplainer(p.model, p.feature_names)
shap_vals = e.explain(FULL_TX)
assert len(shap_vals) == len(p.feature_names)
top = sorted(shap_vals.items(), key=lambda x: abs(x[1]), reverse=True)[0]
print(f"ACT 2  OK  top SHAP: {top[0]} = {top[1]:+.4f}")

# ACT 3
payload = p.build_audit_payload(FULL_TX, pred, score, shap_vals, "0xABC")
assert "payload_hash" in payload
assert len(payload["payload_hash"]) == 64
print(f"ACT 3  OK  payload hash = {payload['payload_hash'][:32]}...")

# ACT 4 — integrity pass
copy = {k: v for k, v in payload.items() if k != "payload_hash"}
recomp = hashlib.sha256(json.dumps(copy, sort_keys=True).encode()).hexdigest()
assert recomp == payload["payload_hash"], "integrity check should pass"
print(f"ACT 4  OK  integrity verified (hashes match)")

# ACT 5 — tamper detection
import copy as _copy
tampered = _copy.deepcopy(payload)
first_feat = list(tampered["shap_values"].keys())[0]
tampered["shap_values"][first_feat] += 0.35
tc = {k: v for k, v in tampered.items() if k != "payload_hash"}
th = hashlib.sha256(json.dumps(tc, sort_keys=True).encode()).hexdigest()
assert th != payload["payload_hash"], "tamper should be detected"
diff = sum(a != b for a, b in zip(payload["payload_hash"], th))
print(f"ACT 5  OK  tamper detected — {diff}/64 hash chars changed")

print("\nAll 5 acts verified. demo.py is ready to run.")
