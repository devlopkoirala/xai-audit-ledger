# Model Files — Backend ML Models

This directory contains trained model files for the XAI Audit Ledger pipeline.

## IEEE-CIS Fraud Detection (Primary — 211 features)

| File | Description |
|------|-------------|
| `ieee_cis_226_model.joblib` | XGBoost ensemble (8.76 MB) |
| `ieee_cis_iso_calibrator.joblib` | Isotonic calibration (fitted on val set) |
| `ieee_cis_lr_pipe.joblib` | LogisticRegression pipe (soft-vote member) |
| `ieee_cis_feature_names.json` | 211 feature names in training order |
| `ieee_cis_model_config.json` | Model version, threshold, metrics, config |

## South German Credit (Secondary — for TRL-6 multi-dataset validation)

| File | Description | Status |
|------|-------------|--------|
| `sgc_model.joblib` | XGBoost + SMOTE model | present (exported from the evidence notebook) |
| `sgc_feature_names.json` | Feature names list | present (exported from the evidence notebook) |

### How the SGC model was produced (evidence notebook):

```python
import joblib, json

# After training the SGC model:
joblib.dump(sgc_model, 'sgc_model.joblib')

# Feature names (must match training order):
with open('sgc_feature_names.json', 'w') as f:
    json.dump(list(X_train.columns), f)
```

Then copy both files to: `backend/ml/models/`

## Model Switching

The pipeline selects models via the `ACTIVE_DATASET` environment variable:

```bash
# IEEE-CIS (default):
ACTIVE_DATASET=ieee_cis .venv/Scripts/python scripts/benchmark.py

# South German Credit:
ACTIVE_DATASET=sgc .venv/Scripts/python scripts/benchmark.py --dataset sgc
```

Or use the `--dataset` flag in benchmark scripts (sets ACTIVE_DATASET internally).
