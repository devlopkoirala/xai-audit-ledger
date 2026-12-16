"""
FastAPI application for XAI Audit Ledger.

Provides endpoints for:
- ML inference with SHAP explanations
- IPFS storage of audit payloads
- Blockchain recording of audit CIDs
- Integrity verification
"""

import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting XAI Audit Ledger API")
    yield
    logger.info("Shutting down XAI Audit Ledger API")


app = FastAPI(
    title="XAI Audit Ledger",
    description=(
        "SDN-enforced immutable audit trails for Explainable AI "
        "using Blockchain and IPFS"
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "xai-audit-ledger"}
