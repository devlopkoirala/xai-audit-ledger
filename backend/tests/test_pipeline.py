"""Unit tests for the ML pipeline."""

import hashlib
import json

import numpy as np
import pytest

from backend.ml.pipeline import MLPipeline, FEATURE_NAMES


@pytest.fixture(scope="module")
def pipeline():
    return MLPipeline()


@pytest.fixture
def sample_features():
    return {
        "age": 35.0,
        "income": 75000.0,
        "loan_amount": 15000.0,
        "loan_duration_months": 36.0,
        "credit_score": 720.0,
        "num_existing_loans": 1.0,
        "employment_years": 8.0,
        "debt_to_income_ratio": 0.25,
        "has_default_history": 0.0,
        "savings_balance": 20000.0,
    }


class TestMLPipeline:
    def test_feature_names(self, pipeline):
        # Feature names come from the loaded model's companion file
        assert len(pipeline.feature_names) >= 1
        assert all(isinstance(f, str) for f in pipeline.feature_names)

    def test_predict_returns_binary(self, pipeline, sample_features):
        # Use features that match whatever the pipeline currently uses
        features = {f: 1.0 for f in pipeline.feature_names}
        prediction, proba = pipeline.predict(features)
        assert prediction in (0, 1)
        assert 0.0 <= proba <= 1.0

    def test_predict_missing_features_uses_zero(self, pipeline):
        prediction, proba = pipeline.predict({})
        assert prediction in (0, 1)

    def test_features_to_array_shape(self, pipeline, sample_features):
        features = {f: 1.0 for f in pipeline.feature_names}
        arr = pipeline._features_to_array(features)
        assert arr.shape == (1, len(pipeline.feature_names))

    def test_features_to_array_order(self, pipeline):
        features = {name: float(i) for i, name in enumerate(pipeline.feature_names)}
        arr = pipeline._features_to_array(features)
        expected = np.array([[float(i) for i in range(len(pipeline.feature_names))]])
        np.testing.assert_array_equal(arr, expected)

    def test_build_audit_payload_keys(self, pipeline, sample_features):
        features = {f: 1.0 for f in pipeline.feature_names}
        prediction, proba = pipeline.predict(features)
        shap_values = {f: 0.1 for f in pipeline.feature_names}
        payload = pipeline.build_audit_payload(
            features=sample_features,
            prediction=prediction,
            proba=proba,
            shap_values=shap_values,
            uploader_address="0xABC",
        )
        required_keys = {
            "inference_id",
            "schema_version",
            "timestamp",
            "input_features_hash",
            "shap_values",
            "prediction",
            "fraud_score",
            "prediction_proba",
            "model_version",
            "model_hash",
            "explainer_version",
            "dataset_snapshot_id",
            "uploader_address",
            "payload_hash",
        }
        assert required_keys.issubset(set(payload.keys()))

    def test_build_audit_payload_hash_reproducible(self, pipeline, sample_features):
        features = {f: 1.0 for f in pipeline.feature_names}
        prediction, proba = pipeline.predict(features)
        shap_values = {f: 0.1 for f in pipeline.feature_names}
        payload = pipeline.build_audit_payload(
            features=features,
            prediction=prediction,
            proba=proba,
            shap_values=shap_values,
            uploader_address="0xABC",
        )
        # Recompute hash manually
        payload_copy = {k: v for k, v in payload.items() if k != "payload_hash"}
        expected_hash = hashlib.sha256(
            json.dumps(payload_copy, sort_keys=True).encode()
        ).hexdigest()
        assert payload["payload_hash"] == expected_hash

    def test_input_features_hash_is_deterministic(self, pipeline, sample_features):
        features = {f: 1.0 for f in pipeline.feature_names}
        shap_values = {f: 0.1 for f in pipeline.feature_names}
        prediction, proba = pipeline.predict(features)
        payload1 = pipeline.build_audit_payload(
            features=features, prediction=prediction, proba=proba,
            shap_values=shap_values, uploader_address="0xABC",
        )
        payload2 = pipeline.build_audit_payload(
            features=features, prediction=prediction, proba=proba,
            shap_values=shap_values, uploader_address="0xABC",
        )
        assert payload1["input_features_hash"] == payload2["input_features_hash"]

    def test_different_features_different_hash(self, pipeline):
        features1 = {f: 1.0 for f in pipeline.feature_names}
        features2 = {f: 2.0 for f in pipeline.feature_names}
        payload1 = pipeline.build_audit_payload(
            features=features1, prediction=1, proba=0.8,
            shap_values={}, uploader_address="0xABC",
        )
        payload2 = pipeline.build_audit_payload(
            features=features2, prediction=1, proba=0.8,
            shap_values={}, uploader_address="0xABC",
        )
        assert payload1["input_features_hash"] != payload2["input_features_hash"]

    def test_model_version_set(self, pipeline):
        assert pipeline.model_version is not None
        assert len(pipeline.model_version) > 0

    def test_model_hash_is_hex_string(self, pipeline):
        """model_hash should be a 64-char hex string or 'model-not-persisted'."""
        assert pipeline.model_hash is not None
        if pipeline.model_hash != "model-not-persisted":
            assert len(pipeline.model_hash) == 64

    def test_explainer_version_set(self, pipeline):
        assert pipeline.explainer_version is not None
        assert len(pipeline.explainer_version) > 0

    def test_dataset_snapshot_id_set(self, pipeline):
        assert pipeline.dataset_snapshot_id is not None
        assert len(pipeline.dataset_snapshot_id) > 0

    def test_fraud_score_in_payload(self, pipeline, sample_features):
        prediction, proba = pipeline.predict(sample_features)
        shap_values = {f: 0.1 for f in FEATURE_NAMES}
        payload = pipeline.build_audit_payload(
            features=sample_features,
            prediction=prediction,
            proba=proba,
            shap_values=shap_values,
            uploader_address="0xABC",
        )
        assert "fraud_score" in payload
        assert 0.0 <= payload["fraud_score"] <= 1.0

    def test_lime_values_optional(self, pipeline, sample_features):
        """payload can carry optional lime_values without affecting hash stability."""
        prediction, proba = pipeline.predict(sample_features)
        shap_values = {f: 0.1 for f in FEATURE_NAMES}
        lime_values = {f: 0.05 for f in FEATURE_NAMES}
        payload = pipeline.build_audit_payload(
            features=sample_features,
            prediction=prediction,
            proba=proba,
            shap_values=shap_values,
            uploader_address="0xABC",
            lime_values=lime_values,
        )
        assert "lime_values" in payload
        assert payload["lime_values"] == lime_values
