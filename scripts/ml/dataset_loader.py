#!/usr/bin/env python3
"""
Sample dataset loader for XAI Audit Ledger benchmarks.

Supports:
- Synthetic credit scoring dataset (always available)
- IEEE-CIS Fraud Detection dataset (if files present)

Usage:
  from scripts.dataset_loader import load_dataset
  X, y, feature_names = load_dataset("synthetic")
"""

import logging
import os
from typing import Tuple, List

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

IEEE_CIS_PATH = os.getenv("IEEE_CIS_PATH", "data/ieee_cis")

FEATURE_NAMES = [
    "age",
    "income",
    "loan_amount",
    "loan_duration_months",
    "credit_score",
    "num_existing_loans",
    "employment_years",
    "debt_to_income_ratio",
    "has_default_history",
    "savings_balance",
]


def load_synthetic(n_samples: int = 2000, seed: int = 42) -> Tuple[pd.DataFrame, pd.Series, List[str]]:
    """
    Generate a synthetic credit scoring dataset.

    Returns:
        X: Feature DataFrame
        y: Binary label Series (1=approved, 0=denied)
        feature_names: List of feature column names
    """
    rng = np.random.default_rng(seed)

    X = pd.DataFrame({
        "age": rng.integers(18, 75, n_samples).astype(float),
        "income": rng.uniform(20000, 200000, n_samples),
        "loan_amount": rng.uniform(1000, 50000, n_samples),
        "loan_duration_months": rng.integers(6, 120, n_samples).astype(float),
        "credit_score": rng.integers(300, 850, n_samples).astype(float),
        "num_existing_loans": rng.integers(0, 5, n_samples).astype(float),
        "employment_years": rng.uniform(0, 40, n_samples),
        "debt_to_income_ratio": rng.uniform(0, 0.8, n_samples),
        "has_default_history": rng.integers(0, 2, n_samples).astype(float),
        "savings_balance": rng.uniform(0, 100000, n_samples),
    })

    score = (
        X["credit_score"] / 850.0
        + X["income"] / 200000.0
        - X["debt_to_income_ratio"]
        - X["has_default_history"] * 0.5
    )
    y = (score > score.median()).astype(int)
    y.name = "approved"

    logger.info(
        "Synthetic dataset: %d samples, %d features, %.1f%% positive",
        n_samples, len(FEATURE_NAMES), y.mean() * 100,
    )
    return X, y, FEATURE_NAMES


def load_ieee_cis() -> Tuple[pd.DataFrame, pd.Series, List[str]]:
    """
    Load a subset of the IEEE-CIS Fraud Detection dataset.

    Requires train_transaction.csv in IEEE_CIS_PATH.
    Falls back to synthetic if not available.
    """
    train_path = os.path.join(IEEE_CIS_PATH, "train_transaction.csv")
    if not os.path.exists(train_path):
        logger.warning(
            "IEEE-CIS dataset not found at %s. Falling back to synthetic.", train_path
        )
        return load_synthetic()

    df = pd.read_csv(train_path, nrows=5000)
    feature_cols = [
        c for c in df.columns
        if c not in ("isFraud", "TransactionID") and df[c].dtype in (float, int)
    ][:10]
    X = df[feature_cols].fillna(0.0)
    y = df["isFraud"].astype(int)

    logger.info(
        "IEEE-CIS dataset: %d samples, %d features, %.1f%% fraud",
        len(X), len(feature_cols), y.mean() * 100,
    )
    return X, y, list(X.columns)


def load_dataset(name: str = "synthetic", **kwargs) -> Tuple[pd.DataFrame, pd.Series, List[str]]:
    """
    Load dataset by name.

    Args:
        name: "synthetic" or "ieee_cis"
    """
    if name == "synthetic":
        return load_synthetic(**kwargs)
    elif name == "ieee_cis":
        return load_ieee_cis()
    else:
        raise ValueError(f"Unknown dataset: {name}. Choose 'synthetic' or 'ieee_cis'.")
