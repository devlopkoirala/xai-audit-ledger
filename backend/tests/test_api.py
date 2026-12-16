"""Integration tests for the FastAPI application."""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport

from backend.main import app
from backend.api import routes
from backend.ipfs_client.client import _MockIPFSClient
from backend.web3_client.client import _MockContract


@pytest.fixture(autouse=True)
def reset_singletons():
    """Reset cached singletons between tests."""
    routes._ml_pipeline = None
    routes._shap_explainer = None
    routes._ipfs_client = None
    routes._blockchain_client = None
    yield
    routes._ml_pipeline = None
    routes._shap_explainer = None
    routes._ipfs_client = None
    routes._blockchain_client = None


@pytest.fixture
def sample_features():
    return {
        "age": 30.0,
        "income": 60000.0,
        "loan_amount": 10000.0,
        "loan_duration_months": 24.0,
        "credit_score": 680.0,
        "num_existing_loans": 1.0,
        "employment_years": 5.0,
        "debt_to_income_ratio": 0.3,
        "has_default_history": 0.0,
        "savings_balance": 15000.0,
    }


@pytest.mark.asyncio
class TestHealthEndpoint:
    async def test_health_check(self):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


@pytest.mark.asyncio
class TestInferEndpoint:
    async def test_infer_returns_200(self, sample_features):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/infer",
                json={"features": sample_features},
            )
        assert response.status_code == 200

    async def test_infer_response_schema(self, sample_features):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/infer",
                json={"features": sample_features},
            )
        data = response.json()
        assert "inference_id" in data
        assert "prediction" in data
        assert "fraud_score" in data
        assert "shap_values" in data
        assert "cid" in data
        assert "tx_hash" in data
        assert "payload_hash" in data
        assert "model_version" in data
        assert "model_hash" in data
        assert "explainer_version" in data
        assert "dataset_snapshot_id" in data

    async def test_infer_prediction_binary(self, sample_features):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/infer",
                json={"features": sample_features},
            )
        data = response.json()
        assert data["prediction"] in (0, 1)
        assert 0.0 <= data["prediction_proba"] <= 1.0

    async def test_infer_shap_has_all_features(self, sample_features):
        from backend.ml.pipeline import MLPipeline
        pipeline = MLPipeline()

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            # Build features that match the loaded model
            features = {f: 1.0 for f in pipeline.feature_names}
            response = await client.post(
                "/api/v1/infer",
                json={"features": features},
            )
        assert response.status_code == 200
        data = response.json()
        assert set(data["shap_values"].keys()) == set(pipeline.feature_names)


@pytest.mark.asyncio
class TestVerifyEndpoint:
    async def test_verify_valid_record(self, sample_features):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            infer_resp = await client.post(
                "/api/v1/infer",
                json={"features": sample_features},
            )
            assert infer_resp.status_code == 200
            inference_id = infer_resp.json()["inference_id"]

            verify_resp = await client.post(
                "/api/v1/verify",
                json={"inference_id": inference_id},
            )
        assert verify_resp.status_code == 200
        verify_data = verify_resp.json()
        assert verify_data["inference_id"] == inference_id

    async def test_verify_missing_record_returns_404(self):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://test"
        ) as client:
            response = await client.post(
                "/api/v1/verify",
                json={"inference_id": "nonexistent-id"},
            )
        assert response.status_code == 404
