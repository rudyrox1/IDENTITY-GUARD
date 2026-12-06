"""Runtime configuration.

All secrets are read from environment variables, which are populated from a
``.env`` file locally (via python-dotenv) or from the ``env_file`` entry in
``docker-compose.yml`` inside the container.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

from dotenv import load_dotenv

# Reads ./.env if present (local development). In Docker the environment is
# supplied by compose's ``env_file`` and this call is a harmless no-op.
load_dotenv()


def _require(name: str) -> str:
    """Fetch a required env var, failing fast with actionable guidance."""
    value = (os.getenv(name) or "").strip()
    if not value:
        raise RuntimeError(
            f"Missing required environment variable '{name}'. "
            f"Copy .env.example to .env and set it (see INSTALLATION.md)."
        )
    return value


def _int_env(name: str, default: int) -> int:
    try:
        value = int((os.getenv(name) or "").strip() or default)
    except ValueError as exc:
        raise RuntimeError(f"Environment variable '{name}' must be an integer.") from exc
    return value


@dataclass(frozen=True)
class Settings:
    """Immutable runtime configuration."""

    crypto_key: str
    api_keys: tuple[str, ...]
    entities: tuple[str, ...]
    language: str
    min_score: float
    max_text_length: int
    log_level: str
    expose_docs: bool


@lru_cache
def get_settings() -> Settings:
    """Build and cache the application settings from the environment."""
    crypto_key = _require("CRYPTO_KEY")

    raw_api_key = _require("API_KEY")
    api_keys = tuple(k.strip() for k in raw_api_key.split(",") if k.strip())

    default_entities = "PERSON,US_SSN,LOCATION,PHONE_NUMBER,EMAIL_ADDRESS,CREDIT_CARD,CRYPTO,IBAN_CODE,IP_ADDRESS,MAC_ADDRESS"
    entities = tuple(
        e.strip().upper()
        for e in os.getenv("PII_ENTITIES", default_entities).split(",")
        if e.strip()
    )

    language = (os.getenv("PII_LANGUAGE") or "en").strip() or "en"

    min_score = float(os.getenv("MIN_SCORE") or "0.5")
    if not 0.0 <= min_score <= 1.0:
        raise RuntimeError("MIN_SCORE must be a number between 0 and 1.")

    max_text_length = _int_env("MAX_TEXT_LENGTH", 1_000_000)
    if max_text_length <= 0:
        raise RuntimeError("MAX_TEXT_LENGTH must be a positive integer (characters).")

    log_level = (os.getenv("LOG_LEVEL") or "INFO").strip().upper() or "INFO"

    expose_docs = (os.getenv("EXPOSE_DOCS") or "true").strip().lower() not in {
        "0", "false", "no", "off",
    }

    return Settings(
        crypto_key=crypto_key,
        api_keys=api_keys,
        entities=entities,
        language=language,
        min_score=min_score,
        max_text_length=max_text_length,
        log_level=log_level,
        expose_docs=expose_docs,
    )
