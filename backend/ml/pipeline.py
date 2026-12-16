

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

logger = logging.getLogger(__name__)

MODEL_TYPE = os.getenv("MODEL_TYPE", "xgboost")
MODEL_VERSION = os.getenv(
    "MODEL_VERSION", "XGBoost_v5_n600_d9_lr0.03_SPW_BehavFeats_Ensemble"
)
EXPLAINER_VERSION = os.getenv("EXPLAINER_VERSION", "shap-0.45.0")
DATASET_SNAPSHOT_ID = os.getenv("DATASET_SNAPSHOT_ID", "ieee_cis_fraud_2019")
CLASSIFICATION_THRESHOLD = float(os.getenv("CLASSIFICATION_THRESHOLD", "0.1667"))

# Model paths
# Primary: IEEE-CIS 211-feature ensemble in backend/ml/models/
_IEEE_CIS_MODEL_DIR = os.path.join(os.path.dirname(__file__), "models")
_IEEE_CIS_MODEL_PATH = os.path.join(_IEEE_CIS_MODEL_DIR, "ieee_cis_226_model.joblib")
_IEEE_CIS_CALIBRATOR_PATH = os.path.join(_IEEE_CIS_MODEL_DIR, "ieee_cis_iso_calibrator.joblib")
_IEEE_CIS_LR_PATH = os.path.join(_IEEE_CIS_MODEL_DIR, "ieee_cis_lr_pipe.joblib")
_IEEE_CIS_FEATURES_PATH = os.path.join(_IEEE_CIS_MODEL_DIR, "ieee_cis_feature_names.json")
_IEEE_CIS_CONFIG_PATH = os.path.join(_IEEE_CIS_MODEL_DIR, "ieee_cis_model_config.json")

# Secondary: South German Credit model (for multi-dataset TRL-6 validation)
_SGC_MODEL_PATH = os.path.join(_IEEE_CIS_MODEL_DIR, "sgc_model.joblib")
_SGC_FEATURES_PATH = os.path.join(_IEEE_CIS_MODEL_DIR, "sgc_feature_names.json")

# Active dataset selection (set via env or --dataset flag in scripts)
ACTIVE_DATASET = os.getenv("ACTIVE_DATASET", "ieee_cis")  # "ieee_cis" or "sgc"

# Fallback: legacy synthetic model (trains from scratch if not found)
_DEFAULT_MODEL_PATH = os.path.join(
    os.path.dirname(__file__), "models", "fallback_model.joblib"
)
MODEL_PATH = os.getenv("MODEL_PATH", _DEFAULT_MODEL_PATH)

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


def _compute_model_hash(model_path: str) -> str:
    """Compute SHA-256 hash of the serialised model file for provenance tracking."""
    if not os.path.exists(model_path):
        return "model-not-persisted"
    h = hashlib.sha256()
    with open(model_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _feature_names_path(model_path: str) -> str:
    """Return the path where feature names are stored alongside a model."""
    return model_path.replace(".joblib", "_feature_names.json")


class MLPipeline:
    """Credit scoring ML pipeline — IEEE-CIS ensemble or synthetic fallback."""

    def __init__(self):
        self.model_version = MODEL_VERSION
        self.explainer_version = EXPLAINER_VERSION
        self.dataset_snapshot_id = DATASET_SNAPSHOT_ID
        self.threshold = CLASSIFICATION_THRESHOLD
        self.calibrator = None
        self.lr_pipe = None
        self.is_ensemble = False
        # Load model: try IEEE-CIS ensemble first, fall back to legacy
        self.model, self.feature_names = self._load_or_train()
        self.model_hash = _compute_model_hash(
            _IEEE_CIS_MODEL_PATH if self.is_ensemble else MODEL_PATH
        )

    def _load_or_train(self):
        """Load model based on ACTIVE_DATASET setting."""
        # Priority 0: SGC model if requested
        if ACTIVE_DATASET == "sgc" and os.path.exists(_SGC_MODEL_PATH):
            return self._load_sgc_model()

        # Priority 1: IEEE-CIS 211-feature ensemble
        if os.path.exists(_IEEE_CIS_MODEL_PATH):
            return self._load_ieee_cis_ensemble()

        # Priority 2: Legacy model at MODEL_PATH
        fn_path = _feature_names_path(MODEL_PATH)
        if os.path.exists(MODEL_PATH):
            logger.info("Loading legacy model from %s", MODEL_PATH)
            model = joblib.load(MODEL_PATH)
            if os.path.exists(fn_path):
                with open(fn_path) as f:
                    feature_names = json.load(f)
                logger.info("Loaded %d feature names from %s", len(feature_names), fn_path)
            else:
                logger.warning(
                    "Feature-names file not found at %s; using default 10-feature list.", fn_path
                )
                feature_names = FEATURE_NAMES
            return model, feature_names

        # Priority 3: Train synthetic
        logger.info("Training new %s model on synthetic data", MODEL_TYPE)
        return self._train_model()

    def _load_sgc_model(self):
        """Load South German Credit model for multi-dataset TRL-6 validation."""
        logger.info("Loading South German Credit model from %s", _SGC_MODEL_PATH)
        model = joblib.load(_SGC_MODEL_PATH)

        with open(_SGC_FEATURES_PATH) as f:
            feature_names = json.load(f)

        self.model_version = "SGC_XGBoost_SMOTE_v1"
        self.dataset_snapshot_id = "south_german_credit_1000"
        self.threshold = 0.6247
        self.is_ensemble = False
        logger.info("SGC model ready (%d features)", len(feature_names))
        return model, feature_names

    def _load_ieee_cis_ensemble(self):
        """Load the production IEEE-CIS fraud detection ensemble.

        Model architecture:
          - XGBoost (primary) with scale_pos_weight
          - Isotonic calibrator (fitted on validation set)
          - LogisticRegression pipe (secondary ensemble member)
          - Soft-vote ensemble prediction

        For SHAP, we use the XGBoost model directly (TreeExplainer).
        For prediction, we use calibrated probabilities if available.
        """
        logger.info("Loading IEEE-CIS ensemble from %s", _IEEE_CIS_MODEL_DIR)

        # Load primary XGBoost model
        model = joblib.load(_IEEE_CIS_MODEL_PATH)
        logger.info("  XGBoost model loaded (%.1f MB)", os.path.getsize(_IEEE_CIS_MODEL_PATH) / 1e6)

        # Load calibrator
        if os.path.exists(_IEEE_CIS_CALIBRATOR_PATH):
            self.calibrator = joblib.load(_IEEE_CIS_CALIBRATOR_PATH)
            logger.info("  Isotonic calibrator loaded")

        # Load LR pipe (for ensemble)
        if os.path.exists(_IEEE_CIS_LR_PATH):
            self.lr_pipe = joblib.load(_IEEE_CIS_LR_PATH)
            logger.info("  LogisticRegression pipe loaded")

        # Load feature names
        with open(_IEEE_CIS_FEATURES_PATH) as f:
            feature_names = json.load(f)
        logger.info("  Feature names: %d features", len(feature_names))

        # Load config
        if os.path.exists(_IEEE_CIS_CONFIG_PATH):
            with open(_IEEE_CIS_CONFIG_PATH) as f:
                config = json.load(f)
            self.model_version = config.get("model_version", self.model_version)
            self.threshold = config.get("classification_threshold", self.threshold)
            self.dataset_snapshot_id = "ieee_cis_fraud_2019"
            logger.info("  Config: version=%s, threshold=%.4f, features=%d",
                        self.model_version, self.threshold, config.get("n_features", len(feature_names)))

        self.is_ensemble = True
        logger.info("IEEE-CIS ensemble ready (%d features, calibrated)", len(feature_names))
        return model, feature_names

    def _train_model(self):
        """Train model on synthetic credit scoring dataset."""
        import json as _json
        rng = np.random.default_rng(42)
        n_samples = 2000

        X = pd.DataFrame(
            {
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
            }
        )
        feature_names = list(X.columns)

        # Synthetic credit decision rule
        score = (
            X["credit_score"] / 850.0
            + X["income"] / 200000.0
            - X["debt_to_income_ratio"]
            - X["has_default_history"] * 0.5
        )
        y = (score > score.median()).astype(int)

        if MODEL_TYPE == "xgboost":
            try:
                from xgboost import XGBClassifier

                model = XGBClassifier(
                    n_estimators=100,
                    max_depth=4,
                    learning_rate=0.1,
                    use_label_encoder=False,
                    eval_metric="logloss",
                    random_state=42,
                )
            except ImportError:
                logger.warning("XGBoost not available, falling back to RandomForest")
                model = RandomForestClassifier(n_estimators=100, random_state=42)
        else:
            model = RandomForestClassifier(n_estimators=100, random_state=42)

        model.fit(X.values, y.values)

        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        joblib.dump(model, MODEL_PATH)
        fn_path = _feature_names_path(MODEL_PATH)
        with open(fn_path, "w") as f:
            _json.dump(feature_names, f)
        logger.info("Model saved to %s (features: %d)", MODEL_PATH, len(feature_names))
        return model, feature_names

    def predict(self, features: Dict[str, float]) -> Tuple[int, float]:
        
        X = self._features_to_array(features)

        if self.is_ensemble and self.calibrator is not None:
            # Get XGBoost raw probability
            xgb_proba = float(self.model.predict_proba(X)[0][1])

            # Apply isotonic calibration
            calibrated_proba = float(
                self.calibrator.predict(np.array([[xgb_proba]]))[0]
            )

            # Soft-vote with LR if available
            if self.lr_pipe is not None:
                try:
                    lr_proba = float(self.lr_pipe.predict_proba(X)[0][1])
                    # Soft-vote: average of calibrated XGBoost and LR
                    final_proba = (calibrated_proba + lr_proba) / 2.0
                except Exception as exc:
                    logger.debug("LR pipe failed (%s), using XGBoost only", exc)
                    final_proba = calibrated_proba
            else:
                final_proba = calibrated_proba

            # Apply cost-based threshold
            prediction = int(final_proba >= self.threshold)
            return prediction, final_proba
        else:
            # Legacy: simple predict
            prediction = int(self.model.predict(X)[0])
            proba = float(self.model.predict_proba(X)[0][1])
            return prediction, proba

    def _features_to_array(self, features: Dict[str, float]) -> np.ndarray:
        """Convert feature dict to numpy array in the correct order."""
        return np.array(
            [[features.get(f, 0.0) for f in self.feature_names]]
        )

    def build_audit_payload(
        self,
        features: Dict[str, float],
        prediction: int,
        proba: float,
        shap_values: Dict[str, float],
        uploader_address: str,
        lime_values: Optional[Dict[str, float]] = None,
        sdn_enforcement_outcome: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Construct the audit payload JSON.

        Schema fields align with the IPFS payload schema spec:
            inference_id, timestamp, input_features_hash, shap_values,
            prediction, fraud_score, model_version, model_hash,
            explainer_version, dataset_snapshot_id, uploader_address,
            lime_values (optional), sdn_enforcement_outcome (optional),
            payload_hash (SHA-256 of all above, computed last)
        """
        input_features_hash = hashlib.sha256(
            json.dumps(features, sort_keys=True).encode()
        ).hexdigest()

        payload: Dict[str, Any] = {
            "inference_id": str(uuid.uuid4()),
            "schema_version": "2.0.0",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "input_features_hash": input_features_hash,
            "shap_values": shap_values,
            "prediction": prediction,
            "fraud_score": round(proba, 6),
            "prediction_proba": proba,          # kept for back-compat
            "model_version": self.model_version,
            "model_hash": self.model_hash,
            "explainer_version": self.explainer_version,
            "dataset_snapshot_id": self.dataset_snapshot_id,
            "uploader_address": uploader_address,
        }

        if lime_values is not None:
            payload["lime_values"] = lime_values

        if sdn_enforcement_outcome is not None:
            payload["sdn_enforcement_outcome"] = sdn_enforcement_outcome

        payload["payload_hash"] = hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode()
        ).hexdigest()

        return payload
