"""HTTP client for the Ryu SDN controller REST API."""

import logging
import os
from typing import Any, Dict

logger = logging.getLogger(__name__)

RYU_API_URL = os.getenv("RYU_API_URL", "http://127.0.0.1:8080")
SDN_ENFORCEMENT_ENABLED = os.getenv("SDN_ENFORCEMENT_ENABLED", "true").lower() == "true"
FRAUD_QUARANTINE_THRESHOLD = float(os.getenv("FRAUD_QUARANTINE_THRESHOLD", "0.9"))


class SDNControllerClient:
    """HTTP client for the Ryu controller REST API."""

    def __init__(self, base_url: str = RYU_API_URL):
        self.base_url = base_url.rstrip("/")
        self._enabled = SDN_ENFORCEMENT_ENABLED

    def block_host(
        self,
        host_ip: str,
        inference_id: str = "",
        reason: str = "integrity_failure",
    ) -> Dict[str, Any]:
        """Instruct the SDN controller to block a host at the switch level."""
        if not self._enabled:
            logger.debug("SDN enforcement disabled; skipping block for %s", host_ip)
            return {"status": "enforcement_disabled", "host_ip": host_ip}

        try:
            import httpx

            resp = httpx.post(
                f"{self.base_url}/policy/block_host",
                json={"host_ip": host_ip, "inference_id": inference_id, "reason": reason},
                timeout=2.0,
            )
            resp.raise_for_status()
            result = resp.json()
            logger.info(
                "SDN block enforced: host=%s inference_id=%s status=%s",
                host_ip, inference_id, result.get("status"),
            )
            return result
        except Exception as exc:
            logger.warning(
                "SDN block_host failed for %s (%s). Policy may not be enforced.",
                host_ip, exc,
            )
            return {"status": "sdn_unreachable", "host_ip": host_ip, "error": str(exc)}

    def quarantine_host(
        self,
        host_ip: str,
        fraud_score: float,
        inference_id: str = "",
    ) -> Dict[str, Any]:
        """Block a high-risk host if fraud_score meets the quarantine threshold."""
        if not self._enabled:
            return {"status": "enforcement_disabled"}

        if fraud_score < FRAUD_QUARANTINE_THRESHOLD:
            return {
                "status": "below_threshold",
                "fraud_score": fraud_score,
                "threshold": FRAUD_QUARANTINE_THRESHOLD,
            }

        try:
            import httpx

            resp = httpx.post(
                f"{self.base_url}/policy/quarantine_host",
                json={
                    "host_ip":      host_ip,
                    "fraud_score":  fraud_score,
                    "inference_id": inference_id,
                },
                timeout=2.0,
            )
            resp.raise_for_status()
            result = resp.json()
            logger.warning(
                "SDN quarantine: host=%s fraud_score=%.4f status=%s",
                host_ip, fraud_score, result.get("status"),
            )
            return result
        except Exception as exc:
            logger.warning("SDN quarantine_host failed: %s", exc)
            return {"status": "sdn_unreachable", "error": str(exc)}

    def unblock_host(self, host_ip: str) -> Dict[str, Any]:
        """Remove the dynamic block rule for a host."""
        if not self._enabled:
            return {"status": "enforcement_disabled"}

        try:
            import httpx

            resp = httpx.request(
                method="DELETE",
                url=f"{self.base_url}/policy/block_host",
                json={"host_ip": host_ip},
                timeout=2.0,
            )
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            logger.warning("SDN unblock_host failed: %s", exc)
            return {"status": "sdn_unreachable", "error": str(exc)}

    def get_blocked_hosts(self) -> list:
        """Return the list of currently blocked hosts from the controller."""
        try:
            import httpx

            resp = httpx.get(f"{self.base_url}/policy/blocks", timeout=2.0)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            logger.warning("SDN get_blocked_hosts failed: %s", exc)
            return []

    def is_healthy(self) -> bool:
        """Return True if the SDN controller is reachable."""
        try:
            import httpx

            resp = httpx.get(f"{self.base_url}/health", timeout=1.0)
            return resp.status_code == 200
        except Exception:
            return False
