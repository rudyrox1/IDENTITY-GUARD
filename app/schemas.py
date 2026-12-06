"""Request/response schemas for the Identity Guard API."""
from __future__ import annotations

from pydantic import BaseModel, Field


class EncryptRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        description="Text that may contain PII entities to be encrypted.",
    )
    min_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description=(
            "Optional detection confidence threshold (0-1). "
            "Defaults to the service MIN_SCORE setting."
        ),
    )


class EncryptResponse(BaseModel):
    text: str = Field(
        ...,
        description="The input text with PII entities replaced by encrypted tokens.",
    )
    entity_count: int = Field(..., description="Total number of PII entities encrypted.")
    detected: dict[str, int] = Field(
        default_factory=dict,
        description="Encrypted entity counts per Presidio entity type.",
    )


class DecryptRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        description="Text containing PII tokens to be decrypted.",
    )


class DecryptResponse(BaseModel):
    text: str = Field(
        ...,
        description="The input text with PII tokens restored to their original values.",
    )
    restored_count: int = Field(..., description="Number of tokens successfully decrypted.")
    failed_count: int = Field(
        ...,
        description=(
            "Tokens that could not be decrypted (wrong key / corrupted). "
            "They are left in the output unchanged so no data is lost."
        ),
    )
