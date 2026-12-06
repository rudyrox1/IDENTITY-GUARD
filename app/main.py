"""Identity Guard - FastAPI application entry point.

Endpoints:
    GET  /            service info
    GET  /health      liveness/readiness probe (no auth)
    POST /v1/encrypt  replace PII entities with encrypted tokens (API key)
    POST /v1/decrypt  restore original PII values from tokens (API key)
"""
from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request

from . import __version__
from .auth import verify_api_key
from .config import get_settings
from .crypto import CryptoService
from .pii import LEGACY_TOKEN_RE, TOKEN_RE, PiiService
from .schemas import DecryptRequest, DecryptResponse, EncryptRequest, EncryptResponse

settings = get_settings()
crypto = CryptoService(settings.crypto_key)
pii_service = PiiService(settings=settings, crypto=crypto)

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s :: %(message)s",
)
logger = logging.getLogger("identity_guard")


def _service_info() -> dict:
    info = {
        "service": "identity-guard",
        "version": __version__,
        "status": "ok",
    }
    try:
        from importlib.metadata import version as _pkg_version

        info["presidio_analyzer"] = _pkg_version("presidio_analyzer")
    except Exception:  # pragma: no cover - metadata always present in Docker
        pass
    return info


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Fail fast at startup if the NLP stack is broken (e.g. missing spaCy model).
    pii_service.analyzer
    logger.info(
        "Identity Guard ready: entities=%s language=%s min_score=%s api_keys_configured=%d",
        ",".join(settings.entities),
        settings.language,
        settings.min_score,
        len(settings.api_keys),
    )
    yield


app = FastAPI(
    title="Identity Guard",
    version=__version__,
    description=(
        "PII guard for LLM traffic: encrypt PII entities out of text before it "
        "leaves your perimeter, then decrypt them back after the LLM responds. "
        "Detection is powered by Microsoft Presidio; values are sealed with "
        "AES-256-GCM tokens."
    ),
    docs_url="/docs" if settings.expose_docs else None,
    redoc_url=None,
    openapi_url="/openapi.json" if settings.expose_docs else None,
    lifespan=lifespan,
)


@app.middleware("http")
async def request_context(request: Request, call_next):
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    start = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = (time.perf_counter() - start) * 1000
    response.headers["X-Request-ID"] = rid
    logger.info(
        "%s %s -> %d (%.1f ms) rid=%s",
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
        rid,
    )
    return response


@app.get("/", tags=["service"])
def root() -> dict:
    return {
        **_service_info(),
        "endpoints": {
            "health": "GET /health",
            "encrypt": "POST /v1/encrypt",
            "decrypt": "POST /v1/decrypt",
            "docs": "/docs" if settings.expose_docs else "disabled (EXPOSE_DOCS=false)",
        },
    }


@app.get("/health", tags=["service"])
def health() -> dict:
    """Liveness/readiness probe. No authentication required."""
    return _service_info()


def _check_length(text: str) -> None:
    if len(text) > settings.max_text_length:
        raise HTTPException(
            status_code=413,
            detail=(
                f"Text exceeds the maximum allowed length of "
                f"{settings.max_text_length} characters."
            ),
        )


@app.post(
    "/v1/encrypt",
    response_model=EncryptResponse,
    dependencies=[Depends(verify_api_key)],
    tags=["pii"],
)
def encrypt(req: EncryptRequest) -> EncryptResponse:
    """Replace detected PII entities with encrypted ``<payload>-pii`` tokens.

    The returned text is identical to the input except that every detected PII
    entity is replaced by a token that carries the AES-256-GCM ciphertext of
    the original value. Non-PII text is byte-for-byte unchanged.
    """
    _check_length(req.text)
    if TOKEN_RE.search(req.text) or LEGACY_TOKEN_RE.search(req.text):
        raise HTTPException(
            status_code=400,
            detail=(
                "Input already contains PII tokens. Restore them with "
                "POST /v1/decrypt before encrypting again."
            ),
        )
    encrypted_text, counts = pii_service.encrypt(req.text, min_score=req.min_score)
    return EncryptResponse(
        text=encrypted_text,
        entity_count=sum(counts.values()),
        detected=counts,
    )


@app.post(
    "/v1/decrypt",
    response_model=DecryptResponse,
    dependencies=[Depends(verify_api_key)],
    tags=["pii"],
)
def decrypt(req: DecryptRequest) -> DecryptResponse:
    """Restore original PII values from ``<payload>-pii`` tokens (legacy ``[[PII:TYPE:payload]]`` tokens still work).

    The returned text is identical to the input except that every token is
    replaced by the original PII value. Tokens that cannot be decrypted
    (wrong key / corruption) are left in place and counted in ``failed_count``.
    """
    _check_length(req.text)
    restored_text, restored, failed = pii_service.decrypt(req.text)
    if failed:
        logger.warning(
            "decrypt: %d token(s) could not be decrypted (wrong CRYPTO_KEY or corrupted)",
            failed,
        )
    return DecryptResponse(
        text=restored_text,
        restored_count=restored,
        failed_count=failed,
    )
