"""API-key authentication.

The client must present one of the configured API keys either as an
``X-API-Key`` header or as ``Authorization: Bearer <key>``.
Comparison is constant-time to avoid timing side channels.
"""
from __future__ import annotations

import hmac

from fastapi import Header, HTTPException

from .config import get_settings


def verify_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> None:
    allowed = get_settings().api_keys

    candidates: list[str] = []
    if x_api_key and x_api_key.strip():
        candidates.append(x_api_key.strip())
    if authorization:
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() == "bearer" and value.strip():
            candidates.append(value.strip())

    for candidate in candidates:
        for key in allowed:
            if hmac.compare_digest(candidate.encode("utf-8"), key.encode("utf-8")):
                return

    raise HTTPException(
        status_code=401,
        detail=(
            "Invalid or missing API key. Send the X-API-Key header "
            "(or 'Authorization: Bearer <key>')."
        ),
        headers={"WWW-Authenticate": "ApiKey"},
    )
