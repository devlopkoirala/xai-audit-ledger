"""IPFS client wrapper using ipfshttpclient."""

import json
import logging
import os
from typing import Any, Dict

logger = logging.getLogger(__name__)

IPFS_API_URL = os.getenv("IPFS_API_URL", "/ip4/127.0.0.1/tcp/5001")


class IPFSClient:
    """Thin wrapper around ipfshttpclient for storing/retrieving audit payloads."""

    def __init__(self, api_url: str = IPFS_API_URL):
        self.api_url = api_url
        self._client = None

    def _get_client(self):
        if self._client is not None:
            return self._client
        try:
            import ipfshttpclient

            self._client = ipfshttpclient.connect(self.api_url)
            logger.info("Connected to IPFS at %s", self.api_url)
        except Exception as exc:
            logger.warning(
                "IPFS connection failed (%s). Using mock client.", exc
            )
            self._client = _MockIPFSClient()
        return self._client

    def store(self, payload: Dict[str, Any]) -> str:
        """Serialize payload to JSON and add to IPFS. Returns CID string."""
        data = json.dumps(payload, sort_keys=True).encode()
        client = self._get_client()
        result = client.add_bytes(data)
        cid = result if isinstance(result, str) else result["Hash"]
        logger.info("Stored payload on IPFS: CID=%s", cid)
        return cid

    def retrieve(self, cid: str) -> Dict[str, Any]:
        """Fetch content by CID and return parsed JSON."""
        client = self._get_client()
        data = client.cat(cid)
        return json.loads(data)


class _MockIPFSClient:
    """In-memory mock for use when IPFS daemon is unavailable."""

    def __init__(self):
        self._store: Dict[str, bytes] = {}

    def add_bytes(self, data: bytes) -> str:
        import hashlib

        cid = "Qm" + hashlib.sha256(data).hexdigest()[:44]
        self._store[cid] = data
        return cid

    def cat(self, cid: str) -> bytes:
        if cid not in self._store:
            raise KeyError(f"CID not found in mock store: {cid}")
        return self._store[cid]
