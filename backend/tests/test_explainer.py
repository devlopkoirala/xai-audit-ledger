"""Unit tests for SHAP explainer."""

import numpy as np
import pytest

from backend.ml.pipeline import MLPipeline, FEATURE_NAMES
from backend.xai.explainer import SHAPExplainer


@pytest.fixture(scope="module")
def pipeline():
    return MLPipeline()


@pytest.fixture(scope="module")
def explainer(pipeline):
    return SHAPExplainer(pipeline.model, pipeline.feature_names)


@pytest.fixture
def sample_features():
    return {
        "age": 40.0,
        "income": 80000.0,
        "loan_amount": 20000.0,
        "loan_duration_months": 48.0,
        "credit_score": 750.0,
        "num_existing_loans": 0.0,
        "employment_years": 10.0,
        "debt_to_income_ratio": 0.2,
        "has_default_history": 0.0,
        "savings_balance": 30000.0,
    }


class TestSHAPExplainer:
    def test_explain_returns_dict(self, explainer, sample_features):
        result = explainer.explain(sample_features)
        assert isinstance(result, dict)

    def test_explain_has_all_features(self, explainer, sample_features):
        # Use the explainer's own feature_names — may differ from FEATURE_NAMES
        # if a different model was loaded
        features = {f: 1.0 for f in explainer.feature_names}
        result = explainer.explain(features)
        assert set(result.keys()) == set(explainer.feature_names)

    def test_explain_values_are_floats(self, explainer, sample_features):
        features = {f: 1.0 for f in explainer.feature_names}
        result = explainer.explain(features)
        for val in result.values():
            assert isinstance(val, float)

    def test_explain_different_inputs_different_values(
        self, explainer, sample_features
    ):
        features_a = {f: 1.0 for f in explainer.feature_names}
        features_b = {f: 999.0 for f in explainer.feature_names}
        result1 = explainer.explain(features_a)
        result2 = explainer.explain(features_b)
        assert result1 != result2
