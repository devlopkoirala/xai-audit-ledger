"""API route definitions for XAI Audit Ledger."""

import logging
import os
from typing import Any, Dict

from fastapi import APIRouter, HTTPException, Request

from ..ml.pipeline import MLPipeline
from ..xai.explainer import SHAPExplainer, LIMEExplainer
from ..ipfs_client.client import IPFSClient
from ..web3_client.client import BlockchainClient
from ..sdn_client.client import SDNControllerClient
from .schemas import (
    InferenceRequest,
    InferenceResponse,
    VerifyRequest,
    VerifyResponse,
    AuditRecord,
)

logger = logging.getLogger(__name__)
router = APIRouter()

FRAUD_QUARANTINE_THRESHOLD = float(os.getenv("FRAUD_QUARANTINE_THRESHOLD", "0.9"))

# Lazy singletons

_ml_pipeline: MLPipeline | None = None
_shap_explainer: SHAPExplainer | None = None
_lime_explainer: LIMEExplainer | None = None
_ipfs_client: IPFSClient | None = None
_blockchain_client: BlockchainClient | None = None
_sdn_client: SDNControllerClient | None = None


def get_ml_pipeline() -> MLPipeline:
    global _ml_pipeline
    if _ml_pipeline is None:
        _ml_pipeline = MLPipeline()
    return _ml_pipeline


def get_shap_explainer(pipeline: MLPipeline) -> SHAPExplainer:
    global _shap_explainer
    if _shap_explainer is None:
        _shap_explainer = SHAPExplainer(pipeline.model, pipeline.feature_names)
    return _shap_explainer


def get_lime_explainer(pipeline: MLPipeline) -> LIMEExplainer:
    global _lime_explainer
    if _lime_explainer is None:
        _lime_explainer = LIMEExplainer(pipeline.model, pipeline.feature_names)
    return _lime_explainer


def get_ipfs_client() -> IPFSClient:
    global _ipfs_client
    if _ipfs_client is None:
        _ipfs_client = IPFSClient()
    return _ipfs_client


def get_blockchain_client() -> BlockchainClient:
    global _blockchain_client
    if _blockchain_client is None:
        _blockchain_client = BlockchainClient()
    return _blockchain_client


def get_sdn_client() -> SDNControllerClient:
    global _sdn_client
    if _sdn_client is None:
        _sdn_client = SDNControllerClient()
    return _sdn_client


# Endpoints

@router.post("/infer", response_model=InferenceResponse)
async def infer(request: InferenceRequest, http_request: Request) -> InferenceResponse:
    """
    Run ML inference, generate SHAP (+ optionally LIME) explanation,
    store audit payload on IPFS, and anchor hash on blockchain.

    If fraud_score meets the quarantine threshold, the client IP is
    reported to the SDN controller before the audit record is written.
    """
    try:
        pipeline   = get_ml_pipeline()
        shap_exp   = get_shap_explainer(pipeline)
        ipfs       = get_ipfs_client()
        blockchain = get_blockchain_client()
        sdn        = get_sdn_client()

        prediction, proba = pipeline.predict(request.features)
        shap_values       = shap_exp.explain(request.features)

        lime_values = None
        if request.include_lime:
            lime_exp    = get_lime_explainer(pipeline)
            lime_values = lime_exp.explain(request.features)

        # Determine SDN enforcement outcome before building the payload
        sdn_outcome = None
        client_ip   = http_request.client.host if http_request.client else None
        if client_ip and proba >= FRAUD_QUARANTINE_THRESHOLD:
            result      = sdn.quarantine_host(
                host_ip=client_ip,
                fraud_score=proba,
            )
            sdn_outcome = result.get("status", "enforcement_attempted")
            logger.warning(
                "High fraud score %.4f from %s — SDN quarantine: %s",
                proba, client_ip, sdn_outcome,
            )

        payload = pipeline.build_audit_payload(
            features=request.features,
            prediction=prediction,
            proba=proba,
            shap_values=shap_values,
            uploader_address=request.uploader_address or blockchain.default_account,
            lime_values=lime_values,
            sdn_enforcement_outcome=sdn_outcome,
        )

        cid      = ipfs.store(payload)
        tx_hash  = blockchain.record_explanation(
            inference_id=payload["inference_id"],
            cid=cid,
            payload_hash=payload["payload_hash"],
            model_version=payload["model_version"],
            model_hash=payload["model_hash"],
            explainer_version=payload["explainer_version"],
        )

        logger.info(
            "Audit recorded: inference_id=%s cid=%s tx=%s model_version=%s",
            payload["inference_id"], cid, tx_hash, payload["model_version"],
        )

        return InferenceResponse(
            inference_id=payload["inference_id"],
            schema_version=payload.get("schema_version", "2.0.0"),
            prediction=prediction,
            fraud_score=payload["fraud_score"],
            prediction_proba=proba,
            shap_values=shap_values,
            lime_values=lime_values,
            cid=cid,
            tx_hash=tx_hash,
            payload_hash=payload["payload_hash"],
            model_version=payload["model_version"],
            model_hash=payload["model_hash"],
            explainer_version=payload["explainer_version"],
            dataset_snapshot_id=payload["dataset_snapshot_id"],
        )
    except Exception as exc:
        logger.exception("Inference failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/verify", response_model=VerifyResponse)
async def verify(request: VerifyRequest, http_request: Request) -> VerifyResponse:
    
    try:
        ipfs       = get_ipfs_client()
        blockchain = get_blockchain_client()
        sdn        = get_sdn_client()

        stored = blockchain.get_audit_record(request.inference_id)
        if not stored:
            raise HTTPException(
                status_code=404,
                detail=f"No record found for inference_id={request.inference_id}",
            )

        payload  = ipfs.retrieve(stored["cid"])
        is_valid = blockchain.verify_integrity(
            inference_id=request.inference_id,
            payload=payload,
        )

        # Dynamic SDN enforcement: block the client if integrity fails
        if not is_valid:
            client_ip = http_request.client.host if http_request.client else None
            if client_ip:
                sdn.block_host(
                    host_ip=client_ip,
                    inference_id=request.inference_id,
                    reason="integrity_failure",
                )
                logger.warning(
                    "Integrity failure for %s — SDN block issued for %s",
                    request.inference_id, client_ip,
                )

        return VerifyResponse(
            inference_id=request.inference_id,
            cid=stored["cid"],
            is_valid=is_valid,
            stored_hash=stored["payload_hash"],
            model_version=stored.get("model_version"),
            integrity_verified_on_chain=stored.get("integrity_verified"),
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Verification failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/audit/{inference_id}", response_model=AuditRecord)
async def get_audit(inference_id: str) -> AuditRecord:
    """Retrieve full audit record from IPFS for a given inference_id (regulatory replay)."""
    try:
        blockchain = get_blockchain_client()
        ipfs       = get_ipfs_client()

        stored = blockchain.get_audit_record(inference_id)
        if not stored:
            raise HTTPException(
                status_code=404,
                detail=f"No record found for inference_id={inference_id}",
            )
        payload: Dict[str, Any] = ipfs.retrieve(stored["cid"])
        return AuditRecord(**payload)
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Audit retrieval failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/sdn/blocks")
async def get_sdn_blocks():
    """Return list of currently blocked hosts from SDN controller."""
    sdn = get_sdn_client()
    return {"blocked_hosts": sdn.get_blocked_hosts()}
