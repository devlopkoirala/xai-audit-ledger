"""IPFS integration utilities for XAI Audit Ledger."""

import hashlib
import json
import logging
import os
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)

IPFS_GATEWAY = os.getenv("IPFS_GATEWAY", "https://ipfs.io/ipfs")
IPFS_API_URL = os.getenv("IPFS_API_URL", "/ip4/127.0.0.1/tcp/5001")


def compute_cid_sha256(content: bytes) -> str:
    """
    Compute a deterministic mock CID using SHA-256.

    In production, the real CID is returned by the IPFS daemon.
    This utility is useful for testing and offline verification.
    """
    digest = hashlib.sha256(content).hexdigest()
    return "Qm" + digest[:44]


def payload_to_bytes(payload: Dict[str, Any]) -> bytes:
    """Serialize audit payload to canonical JSON bytes."""
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def bytes_to_payload(data: bytes) -> Dict[str, Any]:
    """Deserialize audit payload from JSON bytes."""
    return json.loads(data.decode("utf-8"))


def gateway_url(cid: str) -> str:
    """Build public IPFS gateway URL for a CID."""
    return f"{IPFS_GATEWAY}/{cid}"


def verify_cid_content(cid: str, expected_payload: Dict[str, Any]) -> bool:
    """
    Verify that the content at `cid` matches the expected payload.

    Uses the IPFS client to fetch content and compares SHA-256 hash.
    """
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    from backend.ipfs_client.client import IPFSClient

    client = IPFSClient()
    try:
        fetched = client.retrieve(cid)
        fetched_bytes = payload_to_bytes(fetched)
        expected_bytes = payload_to_bytes(expected_payload)
        return hashlib.sha256(fetched_bytes).hexdigest() == hashlib.sha256(expected_bytes).hexdigest()
    except Exception as exc:
        logger.warning("CID content verification failed: %s", exc)
        return False
