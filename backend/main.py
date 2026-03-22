"""FastAPI application — wraps the existing LangGraph swarm behind a REST API."""

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from settings import Settings
from routers import incidents
from services.keyvault import get_openai_key

settings = Settings()

logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: resolve API key from Key Vault or env, set env vars for existing agent code."""
    if settings.use_keyvault and not settings.azure_openai_api_key:
        key = get_openai_key(settings.azure_keyvault_name, settings.azure_keyvault_secret_name)
        if key:
            settings.azure_openai_api_key = key

    # Set env vars so the existing agent code (core/llm.py) picks them up automatically
    if settings.azure_openai_api_key:
        os.environ["AZURE_OPENAI_API_KEY"] = settings.azure_openai_api_key
    os.environ["AZURE_OPENAI_ENDPOINT"] = settings.azure_openai_endpoint
    os.environ["AZURE_OPENAI_DEPLOYMENT"] = settings.azure_openai_deployment
    os.environ["AZURE_OPENAI_API_VERSION"] = settings.azure_openai_api_version

    logger.info(
        f"Backend starting | endpoint={settings.azure_openai_endpoint} | "
        f"deployment={settings.azure_openai_deployment}"
    )
    logger.info(
        f"API key configured: {'yes' if settings.azure_openai_api_key else 'NO — check Key Vault or env var'}"
    )
    yield
    logger.info("Backend shutting down")


app = FastAPI(
    title="DevOps Incident Response Swarm API",
    description="Multi-agent system for automated incident triage, diagnosis, remediation, and communication",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(incidents.router)


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "version": "1.0.0",
        "llm_endpoint": settings.azure_openai_endpoint,
        "llm_deployment": settings.azure_openai_deployment,
        "api_key_configured": bool(settings.azure_openai_api_key),
    }
