#!/usr/bin/env bash
# Download the datasets used by the XAI Audit Ledger pipeline.
#
#   IEEE-CIS Fraud Detection (Kaggle): requires an account, acceptance of the
#   competition rules, and Kaggle API credentials. Raw files land in
#   data/ieee_cis/ and are NOT committed to git (see data/README.md).
#
#   UCI South German Credit: CC BY 4.0, already committed under
#   data/south_german_credit/; this script can re-fetch it if missing.
#
# Usage (from the repository root):
#   bash scripts/download_data.sh            # both datasets
#   bash scripts/download_data.sh ieee       # Kaggle dataset only
#   bash scripts/download_data.sh uci        # UCI dataset only

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DATA_DIR="$REPO_ROOT/data"
ONLY="${1:-all}"

get_ieee_cis() {
    local dest="$DATA_DIR/ieee_cis"
    mkdir -p "$dest"

    if [[ -f "$dest/train_transaction.csv" ]]; then
        echo "IEEE-CIS data already present at $dest - skipping download."
        return
    fi

    echo "IEEE-CIS Fraud Detection is distributed via Kaggle."
    echo "1) Accept the competition rules at:"
    echo "   https://www.kaggle.com/competitions/ieee-fraud-detection/rules"
    echo "2) Place your kaggle.json API token at ~/.kaggle/kaggle.json"
    echo "   or export KAGGLE_USERNAME / KAGGLE_KEY."

    if ! command -v kaggle >/dev/null 2>&1; then
        echo "kaggle CLI not found. Install it with: pip install kaggle" >&2
        exit 1
    fi

    (cd "$DATA_DIR" && kaggle competitions download -c ieee-fraud-detection)
    unzip -o -q "$DATA_DIR/ieee-fraud-detection.zip" -d "$dest"
    rm -f "$DATA_DIR/ieee-fraud-detection.zip"
    echo "IEEE-CIS raw data extracted to $dest (git-ignored; do not commit)."
}

get_south_german_credit() {
    local dest="$DATA_DIR/south_german_credit"
    mkdir -p "$dest"

    if [[ -f "$dest/SouthGermanCredit.asc" ]]; then
        echo "South German Credit already present at $dest - skipping download."
        return
    fi

    local url="https://archive.ics.uci.edu/static/public/573/south+german+credit+update.zip"
    local zip="$DATA_DIR/south_german_credit.zip"
    curl -fL "$url" -o "$zip"

    # The UCI archive stores entries with BZip2 compression; prefer Python's
    # zipfile extractor and fall back to unzip.
    if command -v python3 >/dev/null 2>&1; then
        python3 -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" "$zip" "$dest"
    else
        unzip -o -q "$zip" -d "$dest"
    fi
    rm -f "$zip"

    for name in SouthGermanCredit.asc codetable.txt read_SouthGermanCredit.R; do
        found="$(find "$dest" -name "$name" -type f | head -n 1 || true)"
        if [[ -n "$found" && "$found" != "$dest/$name" ]]; then
            mv "$found" "$dest/$name"
        fi
    done
    find "$dest" -mindepth 1 -type d -exec rm -rf {} + 2>/dev/null || true
    echo "South German Credit extracted to $dest (CC BY 4.0 - see data/ATTRIBUTION.md)."
}

if [[ "$ONLY" == "all" || "$ONLY" == "ieee" ]]; then get_ieee_cis; fi
if [[ "$ONLY" == "all" || "$ONLY" == "uci" ]]; then get_south_german_credit; fi
echo "Done."
