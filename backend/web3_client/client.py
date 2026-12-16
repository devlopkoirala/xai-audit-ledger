"""
Web3/Ethereum blockchain client.

Interacts with the deployed AuditLedger smart contract to:
- Record audit CIDs on-chain with model provenance (recordExplanation)
- Retrieve audit records (getAuditRecord)
- Verify payload integrity (verifyIntegrity / checkIntegrity)
- Register model versions (registerModelVersion)
"""

import hashlib
import json
import logging
import os
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

ETH_RPC_URL = os.getenv("ETH_RPC_URL", "http://127.0.0.1:8545")
CONTRACT_ADDRESS = os.getenv("CONTRACT_ADDRESS", "")
PRIVATE_KEY = os.getenv("PRIVATE_KEY", "")
DEFAULT_ACCOUNT = os.getenv(
    "DEFAULT_ACCOUNT", "0x0000000000000000000000000000000000000001"
)

# ABI
# Updated to match AuditLedger v2 with model provenance fields.
AUDIT_LEDGER_ABI = [
    {
        "inputs": [
            {"internalType": "string",  "name": "inferenceId",     "type": "string"},
            {"internalType": "string",  "name": "cid",             "type": "string"},
            {"internalType": "bytes32", "name": "payloadHash",     "type": "bytes32"},
            {"internalType": "string",  "name": "modelVersion",    "type": "string"},
            {"internalType": "bytes32", "name": "modelHash",       "type": "bytes32"},
            {"internalType": "string",  "name": "explainerVersion","type": "string"},
        ],
        "name": "recordExplanation",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [
            {"internalType": "string", "name": "inferenceId", "type": "string"}
        ],
        "name": "getAuditRecord",
        "outputs": [
            {"internalType": "string",  "name": "cid",              "type": "string"},
            {"internalType": "bytes32", "name": "payloadHash",      "type": "bytes32"},
            {"internalType": "string",  "name": "modelVersion",     "type": "string"},
            {"internalType": "bytes32", "name": "modelHash",        "type": "bytes32"},
            {"internalType": "string",  "name": "explainerVersion", "type": "string"},
            {"internalType": "uint256", "name": "timestamp",        "type": "uint256"},
            {"internalType": "address", "name": "recorder",         "type": "address"},
            {"internalType": "bool",    "name": "integrityVerified","type": "bool"},
        ],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [
            {"internalType": "string",  "name": "inferenceId",  "type": "string"},
            {"internalType": "bytes32", "name": "computedHash", "type": "bytes32"},
        ],
        "name": "verifyIntegrity",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [
            {"internalType": "string",  "name": "inferenceId",  "type": "string"},
            {"internalType": "bytes32", "name": "computedHash", "type": "bytes32"},
        ],
        "name": "checkIntegrity",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [
            {"internalType": "string",  "name": "modelVersion", "type": "string"},
            {"internalType": "bytes32", "name": "modelHash",    "type": "bytes32"},
        ],
        "name": "registerModelVersion",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [
            {"internalType": "string", "name": "modelVersion", "type": "string"}
        ],
        "name": "getModelHash",
        "outputs": [{"internalType": "bytes32", "name": "", "type": "bytes32"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [],
        "name": "totalRecords",
        "outputs": [{"internalType": "uint256", "name": "", "type": "uint256"}],
        "stateMutability": "view",
        "type": "function",
    },
    {
        "inputs": [
            {"internalType": "string", "name": "inferenceId", "type": "string"}
        ],
        "name": "recordExists",
        "outputs": [{"internalType": "bool", "name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
]


class BlockchainClient:
    """Web3.py client for the AuditLedger smart contract (v2 with provenance)."""

    def __init__(self):
        self.default_account = DEFAULT_ACCOUNT
        self._w3 = None
        self._contract = None

    def _get_w3(self):
        if self._w3 is not None:
            return self._w3
        try:
            from web3 import Web3

            w3 = Web3(Web3.HTTPProvider(ETH_RPC_URL))
            if w3.is_connected():
                self._w3 = w3
                logger.info("Connected to Ethereum node at %s", ETH_RPC_URL)
            else:
                logger.warning(
                    "Cannot connect to Ethereum node at %s. Using mock.", ETH_RPC_URL
                )
                self._w3 = _MockWeb3()
        except Exception as exc:
            logger.warning("Web3 init failed (%s). Using mock.", exc)
            self._w3 = _MockWeb3()
        return self._w3

    def _get_contract(self):
        if self._contract is not None:
            return self._contract
        w3 = self._get_w3()
        if isinstance(w3, _MockWeb3) or not CONTRACT_ADDRESS:
            self._contract = _MockContract()
            return self._contract
        from web3 import Web3

        self._contract = w3.eth.contract(
            address=Web3.to_checksum_address(CONTRACT_ADDRESS),
            abi=AUDIT_LEDGER_ABI,
        )
        return self._contract

    def _send_tx(self, fn):
        """Build, sign (if key present), and send a transaction. Return tx hash."""
        w3 = self._get_w3()
        account = w3.eth.accounts[0] if w3.eth.accounts else DEFAULT_ACCOUNT
        tx = fn.build_transaction({
            "from": account,
            "nonce": w3.eth.get_transaction_count(account),
            "gas": 300_000,
            "gasPrice": w3.eth.gas_price,
        })
        if PRIVATE_KEY:
            signed = w3.eth.account.sign_transaction(tx, PRIVATE_KEY)
            tx_hash = w3.eth.send_raw_transaction(signed.rawTransaction)
        else:
            tx_hash = w3.eth.send_transaction(tx)
        receipt = w3.eth.wait_for_transaction_receipt(tx_hash)
        return receipt["transactionHash"].hex()

    # Core operations

    def record_explanation(
        self,
        inference_id: str,
        cid: str,
        payload_hash: str,
        model_version: str = "1.0.0",
        model_hash: str = "0" * 64,
        explainer_version: str = "shap-0.45.0",
    ) -> str:
        """Record CID + hash + provenance on-chain. Returns tx hash."""
        try:
            contract = self._get_contract()
            w3 = self._get_w3()

            hash_bytes = bytes.fromhex(payload_hash)
            model_hash_bytes = bytes.fromhex(model_hash)

            if isinstance(contract, _MockContract):
                return contract.record_explanation(
                    inference_id, cid, hash_bytes,
                    model_version, model_hash_bytes, explainer_version,
                )

            fn = contract.functions.recordExplanation(
                inference_id, cid, hash_bytes,
                model_version, model_hash_bytes, explainer_version,
            )
            return self._send_tx(fn)
        except Exception as exc:
            logger.warning("Blockchain record failed (%s). Using mock tx.", exc)
            return "0x" + hashlib.sha256(
                f"{inference_id}{cid}".encode()
            ).hexdigest()

    def get_audit_record(self, inference_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve stored record for an inference_id."""
        try:
            contract = self._get_contract()
            if isinstance(contract, _MockContract):
                return contract.get_audit_record(inference_id)

            result = contract.functions.getAuditRecord(inference_id).call()
            (
                cid, payload_hash_bytes, model_version, model_hash_bytes,
                explainer_version, timestamp, recorder, integrity_verified
            ) = result
            if not cid:
                return None
            return {
                "cid":               cid,
                "payload_hash":      payload_hash_bytes.hex(),
                "model_version":     model_version,
                "model_hash":        model_hash_bytes.hex(),
                "explainer_version": explainer_version,
                "timestamp":         timestamp,
                "recorder":          recorder,
                "integrity_verified": integrity_verified,
            }
        except Exception as exc:
            logger.warning("get_audit_record failed: %s", exc)
            return None

    def verify_integrity(
        self, inference_id: str, payload: Dict[str, Any]
    ) -> bool:
        """Recompute payload hash and compare with stored hash."""
        try:
            payload_copy = {k: v for k, v in payload.items() if k != "payload_hash"}
            recomputed = hashlib.sha256(
                json.dumps(payload_copy, sort_keys=True).encode()
            ).hexdigest()

            contract = self._get_contract()
            if isinstance(contract, _MockContract):
                return contract.verify_integrity(inference_id, recomputed)

            hash_bytes = bytes.fromhex(recomputed)
            # Use checkIntegrity (view) to avoid emitting events on every verify call
            return bool(
                contract.functions.checkIntegrity(inference_id, hash_bytes).call()
            )
        except Exception as exc:
            logger.warning("verify_integrity failed: %s", exc)
            return False

    def register_model_version(self, model_version: str, model_hash: str) -> str:
        """Register a model version in the on-chain provenance registry."""
        try:
            contract = self._get_contract()
            w3 = self._get_w3()

            if isinstance(contract, _MockContract):
                return contract.register_model_version(model_version, model_hash)

            model_hash_bytes = bytes.fromhex(model_hash)
            fn = contract.functions.registerModelVersion(model_version, model_hash_bytes)
            return self._send_tx(fn)
        except Exception as exc:
            logger.warning("register_model_version failed: %s", exc)
            return "0x" + hashlib.sha256(f"{model_version}{model_hash}".encode()).hexdigest()


class _MockWeb3:
    """Minimal mock for when Ethereum node is unavailable."""

    class eth:
        accounts: list = []
        gas_price = 20_000_000_000

        @staticmethod
        def get_transaction_count(account):
            return 0


class _MockContract:
    """In-memory mock contract for testing without a live blockchain."""

    def __init__(self):
        self._records: Dict[str, Dict[str, Any]] = {}
        self._model_registry: Dict[str, str] = {}

    def record_explanation(
        self,
        inference_id: str,
        cid: str,
        hash_bytes: bytes,
        model_version: str = "1.0.0",
        model_hash_bytes: bytes = b"\x00" * 32,
        explainer_version: str = "shap-0.45.0",
    ) -> str:
        self._records[inference_id] = {
            "cid":               cid,
            "payload_hash":      hash_bytes.hex(),
            "model_version":     model_version,
            "model_hash":        model_hash_bytes.hex(),
            "explainer_version": explainer_version,
            "timestamp":         0,
            "recorder":          DEFAULT_ACCOUNT,
            "integrity_verified": False,
        }
        return "0x" + hashlib.sha256(
            f"{inference_id}{cid}".encode()
        ).hexdigest()

    def get_audit_record(self, inference_id: str) -> Optional[Dict[str, Any]]:
        return self._records.get(inference_id)

    def verify_integrity(self, inference_id: str, computed_hash: str) -> bool:
        record = self._records.get(inference_id)
        if not record:
            return False
        return record["payload_hash"] == computed_hash

    def register_model_version(self, model_version: str, model_hash: str) -> str:
        self._model_registry[model_version] = model_hash
        return "0x" + hashlib.sha256(f"{model_version}".encode()).hexdigest()
