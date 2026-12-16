#!/usr/bin/env python3
"""
IPFS connection and upload tester.

Usage:
  python scripts/evaluation/ipfs_upload_test.py

Tests upload of a sample audit payload to IPFS and retrieves it back.
"""

import json
import sys
import os
import uuid
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from backend.ipfs_client.client import IPFSClient
from backend.ipfs_client.utils import payload_to_bytes, bytes_to_payload, compute_cid_sha256


def main():
    client = IPFSClient()

    test_payload = {
        "inference_id": str(uuid.uuid4()),
        "timestamp": time.time(),
        "prediction": 1,
        "shap_values": {"age": 0.12, "income": 0.34},
        "model_version": "1.0.0",
    }

    print(f"Uploading payload: {json.dumps(test_payload, indent=2)}")

    cid = client.store(test_payload)
    print(f"\nUploaded to IPFS. CID: {cid}")

    retrieved = client.retrieve(cid)
    print(f"\nRetrieved payload: {json.dumps(retrieved, indent=2)}")

    assert retrieved["inference_id"] == test_payload["inference_id"], "Data mismatch!"
    print("\n✓ Upload/retrieve test passed.")


if __name__ == "__main__":
    main()
