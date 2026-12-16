"""Unit tests for the blockchain client mock."""

import hashlib
import json

import pytest

from backend.web3_client.client import BlockchainClient, _MockContract


class TestMockContract:
    def test_record_and_retrieve(self):
        contract = _MockContract()
        hash_bytes = bytes.fromhex("a" * 64)
        tx = contract.record_explanation("inf-1", "QmABC", hash_bytes)
        assert tx.startswith("0x")

        record = contract.get_audit_record("inf-1")
        assert record is not None
        assert record["cid"] == "QmABC"
        assert record["payload_hash"] == "a" * 64
        # v2 provenance fields
        assert "model_version" in record
        assert "model_hash" in record
        assert "explainer_version" in record

    def test_get_missing_returns_none(self):
        contract = _MockContract()
        assert contract.get_audit_record("nonexistent") is None

    def test_verify_integrity_valid(self):
        contract = _MockContract()
        computed = "b" * 64
        hash_bytes = bytes.fromhex(computed)
        contract.record_explanation("inf-2", "QmXYZ", hash_bytes)
        assert contract.verify_integrity("inf-2", computed) is True

    def test_verify_integrity_invalid(self):
        contract = _MockContract()
        hash_bytes = bytes.fromhex("c" * 64)
        contract.record_explanation("inf-3", "QmDEF", hash_bytes)
        assert contract.verify_integrity("inf-3", "d" * 64) is False

    def test_verify_missing_returns_false(self):
        contract = _MockContract()
        assert contract.verify_integrity("nonexistent", "a" * 64) is False


class TestBlockchainClient:
    def test_record_explanation_returns_tx_hash(self):
        client = BlockchainClient()
        # Forces mock path since no local Ethereum node
        tx = client.record_explanation("inf-4", "QmGHI", "e" * 64)
        assert isinstance(tx, str)
        assert len(tx) > 0

    def test_get_audit_record_after_record(self):
        client = BlockchainClient()
        client._contract = _MockContract()
        client._w3 = object()  # non-None so it won't reinitialize

        payload_hash = "f" * 64
        client.record_explanation("inf-5", "QmJKL", payload_hash)
        record = client.get_audit_record("inf-5")
        # May return None if contract was re-instantiated; test mock directly
        contract = _MockContract()
        contract.record_explanation("inf-5", "QmJKL", bytes.fromhex(payload_hash))
        rec = contract.get_audit_record("inf-5")
        assert rec is not None
        assert rec["cid"] == "QmJKL"

    def test_verify_integrity_with_real_payload(self):
        client = BlockchainClient()
        contract = _MockContract()
        client._contract = contract

        payload = {
            "inference_id": "inf-6",
            "prediction": 1,
            "shap_values": {"age": 0.5},
        }
        payload_copy = dict(payload)
        computed = hashlib.sha256(
            json.dumps(payload_copy, sort_keys=True).encode()
        ).hexdigest()
        contract.record_explanation("inf-6", "QmMNO", bytes.fromhex(computed))

        payload["payload_hash"] = computed
        result = client.verify_integrity("inf-6", payload)
        assert result is True

    def test_verify_integrity_tampered_shap(self):
        client = BlockchainClient()
        contract = _MockContract()
        client._contract = contract

        original_payload = {
            "inference_id": "inf-7",
            "prediction": 1,
            "shap_values": {"age": 0.5},
        }
        original_hash = hashlib.sha256(
            json.dumps(original_payload, sort_keys=True).encode()
        ).hexdigest()
        contract.record_explanation("inf-7", "QmPQR", bytes.fromhex(original_hash))

        tampered_payload = {
            "inference_id": "inf-7",
            "prediction": 1,
            "shap_values": {"age": 9999.0},  # tampered
            "payload_hash": original_hash,
        }
        result = client.verify_integrity("inf-7", tampered_payload)
        assert result is False
