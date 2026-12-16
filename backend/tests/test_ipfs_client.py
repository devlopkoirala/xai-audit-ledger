"""Unit tests for IPFS client."""

import json

import pytest

from backend.ipfs_client.client import IPFSClient, _MockIPFSClient


class TestMockIPFSClient:
    def test_add_and_retrieve(self):
        client = _MockIPFSClient()
        payload = {"key": "value", "num": 42}
        data = json.dumps(payload, sort_keys=True).encode()
        cid = client.add_bytes(data)
        assert cid.startswith("Qm")
        retrieved = client.cat(cid)
        assert json.loads(retrieved) == payload

    def test_cid_is_deterministic(self):
        client = _MockIPFSClient()
        data = b"test data"
        cid1 = client.add_bytes(data)
        cid2 = client.add_bytes(data)
        assert cid1 == cid2

    def test_different_data_different_cid(self):
        client = _MockIPFSClient()
        cid1 = client.add_bytes(b"data1")
        cid2 = client.add_bytes(b"data2")
        assert cid1 != cid2

    def test_cat_missing_raises(self):
        client = _MockIPFSClient()
        with pytest.raises(KeyError):
            client.cat("QmNonExistent")


class TestIPFSClientWithMock:
    def test_store_returns_cid(self):
        """IPFSClient falls back to mock when IPFS is unavailable."""
        client = IPFSClient(api_url="/ip4/127.0.0.1/tcp/19999")
        payload = {"inference_id": "abc", "prediction": 1}
        cid = client.store(payload)
        assert isinstance(cid, str)
        assert len(cid) > 0

    def test_store_and_retrieve_roundtrip(self):
        client = IPFSClient(api_url="/ip4/127.0.0.1/tcp/19999")
        payload = {
            "inference_id": "test-123",
            "prediction": 0,
            "shap_values": {"age": 0.1},
        }
        cid = client.store(payload)
        retrieved = client.retrieve(cid)
        assert retrieved["inference_id"] == "test-123"
        assert retrieved["prediction"] == 0
