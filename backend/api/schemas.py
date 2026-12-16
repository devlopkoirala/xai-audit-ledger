"""Pydantic schemas for API request/response models (schema v2.0.0)."""

from typing import Any, Dict, Optional

from pydantic import BaseModel, Field


# Request Models

class InferenceRequest(BaseModel):
    """Request body for the /infer endpoint."""

    features: Dict[str, float] = Field(
        ..., description="Input feature name→value mapping"
    )
    uploader_address: Optional[str] = Field(
        None, description="Ethereum address of the uploader"
    )
    include_lime: bool = Field(
        False, description="Whether to include LIME secondary explanation"
    )


class VerifyRequest(BaseModel):
    inference_id: str


# Response Models

class InferenceResponse(BaseModel):
    """Response from /infer — mirrors the stored IPFS payload schema."""

    inference_id: str
    schema_version: str = "2.0.0"
    prediction: int
    fraud_score: float = Field(description="Predicted probability of fraud/default")
    prediction_proba: float
    shap_values: Dict[str, float]
    lime_values: Optional[Dict[str, float]] = None
    # Integrity
    cid: str
    tx_hash: str
    payload_hash: str
    # Provenance
    model_version: str
    model_hash: str
    explainer_version: str
    dataset_snapshot_id: str


class VerifyResponse(BaseModel):
    inference_id: str
    cid: str
    is_valid: bool
    stored_hash: str
    model_version: Optional[str] = None
    integrity_verified_on_chain: Optional[bool] = None


class AuditRecord(BaseModel):
    """Full audit record returned from /audit/{inference_id}."""

    inference_id: str
    schema_version: Optional[str] = "2.0.0"
    timestamp: str
    input_features_hash: str
    shap_values: Dict[str, float]
    lime_values: Optional[Dict[str, float]] = None
    prediction: int
    fraud_score: Optional[float] = None
    prediction_proba: float
    model_version: str
    model_hash: Optional[str] = None
    explainer_version: Optional[str] = None
    dataset_snapshot_id: Optional[str] = None
    uploader_address: str
    sdn_enforcement_outcome: Optional[str] = None
    payload_hash: Optional[str] = None
