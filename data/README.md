# Data

This directory documents every dataset used by the XAI Audit Ledger pipeline, how to
obtain it, and what is (and is not) committed to this repository.

## Layout

| Path | Contents | Committed? |
|------|----------|------------|
| `data/ieee_cis/` | IEEE-CIS Fraud Detection raw CSVs (`train_transaction.csv`, optionally `train_identity.csv`) | **No** — download yourself (see below) |
| `data/south_german_credit/` | UCI South German Credit raw data (`SouthGermanCredit.asc`), coding table and loader script | **Yes** (CC BY 4.0, see `data/south_german_credit/ATTRIBUTION.md`) |
| `backend/ml/models/` | Trained model files derived from both datasets | Yes (no raw rows) |
| `results/` | Derived evaluation artifacts (metrics, latency logs, SHAP/LIME summaries, tamper set) | Yes (no raw rows) |

## IEEE-CIS Fraud Detection (primary dataset — NOT redistributed)

The primary model is trained on the Kaggle competition dataset
[IEEE-CIS Fraud Detection](https://www.kaggle.com/competitions/ieee-fraud-detection).
The competition terms **forbid redistribution** of the raw data, so no raw CSV from
that competition is committed to this repository (the folder `data/ieee_cis/` is
git-ignored and populated only on your machine).

To reproduce the dataset locally:

1. Create a Kaggle account and **accept the competition rules** at
   <https://www.kaggle.com/competitions/ieee-fraud-detection/rules>.
2. Configure Kaggle credentials — either place your `kaggle.json` API token at
   `%USERPROFILE%\.kaggle\kaggle.json` (Windows) / `~/.kaggle/kaggle.json` (Linux),
   or export `KAGGLE_USERNAME` and `KAGGLE_KEY`.
3. Run one of the bundled helpers from the repository root:
   - Windows (PowerShell): `pwsh scripts/download_data.ps1`
   - Linux/macOS: `bash scripts/download_data.sh`

The scripts download and extract `train_transaction.csv` (and the remaining
competition CSVs) into `data/ieee_cis/`. The deployed model uses
**`train_transaction.csv` only** — 590,540 rows, 211 engineered features,
median imputation, no rows dropped, stratified 64/16/20 split (`random_state=42`).
No identity-table features (`id_01`–`id_38`, `DeviceInfo`, `DeviceType`) are used by
the deployed model. Training entry point: `scripts/ml/train_ieee_cis.py`
(`IEEE_CIS_PATH=data/ieee_cis python scripts/ml/train_ieee_cis.py`).

If the raw data is absent, `scripts/ml/train_ieee_cis.py` falls back to a synthetic
dataset and `scripts/ml/dataset_loader.py` falls back likewise, so all code paths
remain runnable without the Kaggle data.

## South German Credit (secondary dataset — committed)

Used for multi-dataset (TRL-6) validation of the same pipeline. Source:
[UCI dataset 573 — South German Credit (Update)](https://archive.ics.uci.edu/dataset/573/south+german+credit+update),
distributed under **CC BY 4.0**. The raw files are committed under
`data/south_german_credit/`:

- `SouthGermanCredit.asc` — the raw data: 1,000 observations, 20 features, target
  `kredit` (space-separated, German column names; header row included).
- `codetable.txt` — mapping of raw numeric codes to categorical levels.
- `read_SouthGermanCredit.R` — the author's reference loading/recoding script,
  retained verbatim for provenance.

Attribution and licence details: `data/south_german_credit/ATTRIBUTION.md`.
A download script is also bundled (`scripts/download_data.ps1` / `.sh` fetch both
datasets) if you prefer to re-fetch the UCI archive yourself.

## Derived artifacts policy

Only derived artifacts are committed: trained models (`backend/ml/models/`),
aggregate metrics, latency/gas logs, SHAP/LIME summaries and the adversarial
tamper set (`results/`). None of these contain raw IEEE-CIS rows — the tamper set
stores SHA-256 input hashes, SHAP vectors and a small number of derived feature
values produced by the model pipeline. Every committed file is well under 50 MB
(largest: the 8.76 MB primary model), so no Git LFS is required; models can be
regenerated with `scripts/ml/train_ieee_cis.py` once the datasets above are present.
