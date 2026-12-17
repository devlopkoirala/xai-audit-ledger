#!/usr/bin/env pwsh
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
#   pwsh scripts/download_data.ps1            # both datasets
#   pwsh scripts/download_data.ps1 -Only ieee # Kaggle dataset only
#   pwsh scripts/download_data.ps1 -Only uci  # UCI dataset only

param(
    [ValidateSet("all", "ieee", "uci")]
    [string]$Only = "all"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent (Split-Path -Parent $PSCommandPath)
$DataDir = Join-Path $RepoRoot "data"

function Get-IeeeCis {
    $Dest = Join-Path $DataDir "ieee_cis"
    New-Item -ItemType Directory -Path $Dest -Force | Out-Null

    if (Test-Path (Join-Path $Dest "train_transaction.csv")) {
        Write-Host "IEEE-CIS data already present at $Dest - skipping download."
        return
    }

    Write-Host "IEEE-CIS Fraud Detection is distributed via Kaggle."
    Write-Host "1) Accept the competition rules at:"
    Write-Host "   https://www.kaggle.com/competitions/ieee-fraud-detection/rules"
    Write-Host "2) Place your kaggle.json API token at %USERPROFILE%\.kaggle\kaggle.json"
    Write-Host "   or export KAGGLE_USERNAME / KAGGLE_KEY."

    if (-not (Get-Command kaggle -ErrorAction SilentlyContinue)) {
        throw "kaggle CLI not found. Install it with: pip install kaggle"
    }

    $Zip = Join-Path $DataDir "ieee-fraud-detection.zip"
    Push-Location $DataDir
    try {
        kaggle competitions download -c ieee-fraud-detection
        Expand-Archive -Path $Zip -DestinationPath $Dest -Force
        Remove-Item $Zip -Force
    }
    finally {
        Pop-Location
    }
    Write-Host "IEEE-CIS raw data extracted to $Dest (git-ignored; do not commit)."
}

function Get-SouthGermanCredit {
    $Dest = Join-Path $DataDir "south_german_credit"
    New-Item -ItemType Directory -Path $Dest -Force | Out-Null
    $Asc = Join-Path $Dest "SouthGermanCredit.asc"
    if (Test-Path $Asc) {
        Write-Host "South German Credit already present at $Dest - skipping download."
        return
    }

    $Url = "https://archive.ics.uci.edu/static/public/573/south+german+credit+update.zip"
    $Zip = Join-Path $DataDir "south_german_credit.zip"
    Invoke-WebRequest -Uri $Url -OutFile $Zip -UseBasicParsing

    # The UCI archive stores entries with BZip2 compression, which
    # Expand-Archive cannot always handle; fall back to Python's zipfile.
    try {
        Expand-Archive -Path $Zip -DestinationPath $Dest -Force
    }
    catch {
        $py = Get-Command python -ErrorAction SilentlyContinue
        if (-not $py) { throw }
        python -c "import zipfile,sys; zipfile.ZipFile(sys.argv[1]).extractall(sys.argv[2])" $Zip $Dest
    }
    Remove-Item $Zip -Force

    foreach ($name in @("SouthGermanCredit.asc", "codetable.txt", "read_SouthGermanCredit.R")) {
        $Src = Get-ChildItem -Path $Dest -Recurse -Filter $name | Select-Object -First 1
        if ($Src -and $Src.FullName -ne (Join-Path $Dest $name)) {
            Move-Item $Src.FullName (Join-Path $Dest $name) -Force
        }
    }
    # Remove any nested extraction leftovers.
    Get-ChildItem -Path $Dest -Directory | Remove-Item -Recurse -Force
    Write-Host "South German Credit extracted to $Dest (CC BY 4.0 - see data/ATTRIBUTION.md)."
}

if ($Only -in @("all", "ieee")) { Get-IeeeCis }
if ($Only -in @("all", "uci")) { Get-SouthGermanCredit }
Write-Host "Done."
