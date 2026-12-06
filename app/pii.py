"""PII tokenization built on the Microsoft Presidio analyzer.

``PiiService.encrypt`` detects PII entities with Presidio's ``AnalyzerEngine``
and replaces each one with an opaque, self-contained token:

    <AES-256-GCM payload>-pii

where the payload is urlsafe base64 (no padding) of
``12-byte nonce || ciphertext || 16-byte auth tag`` and ``-pii`` is a literal
suffix marking the string as an Identity Guard token.

``PiiService.decrypt`` scans for those tokens (and for legacy
``[[PII:<ENTITY_TYPE>:<payload>]]`` tokens for backward compatibility) and
restores the original values. Decryption is type-agnostic and stateless - the
only state needed is the shared ``CRYPTO_KEY``, so any instance of the
service (or the same one) can round-trip tokens produced by any other.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from presidio_analyzer import AnalyzerEngine

from .config import Settings
from .crypto import CryptoService

# Current token: <payload>-pii (urlsafe base64 without padding, min 39 chars
# for a 1-byte value, plus the 4-char "-pii" suffix).
# The lookbehind keeps tokens from matching in the middle of a longer word.
TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9_-]{32,}-pii")

# Legacy token (pre-1.1): [[PII:<ENTITY_TYPE>:<payload>]] — still decryptable.
LEGACY_TOKEN_RE = re.compile(r"\[\[PII:([A-Z0-9_]+):([A-Za-z0-9_-]+)\]\]")

SUFFIX = "-pii"


def _span_entity_type(span) -> str:
    """Entity type of a Presidio result, tolerant to version API differences.

    Newer Presidio releases expose ``entity_type``; older ones exposed
    ``entity``.
    """
    return getattr(span, "entity_type", None) or getattr(span, "entity", "")


@dataclass
class PiiService:
    """Wraps Presidio detection plus token encryption/decryption."""

    settings: Settings
    crypto: CryptoService
    _analyzer: AnalyzerEngine | None = field(default=None, init=False, repr=False)

    @property
    def analyzer(self) -> AnalyzerEngine:
        """Lazily initialize the Presidio analyzer (loads the spaCy model)."""
        if self._analyzer is None:
            self._analyzer = AnalyzerEngine()
        return self._analyzer

    def _accepted_spans(self, results, min_score: float):
        """Filter by confidence, then drop overlapping spans (keep longest)."""
        spans = sorted(
            (r for r in results if r.score >= min_score),
            key=lambda r: (r.start, -r.end),
        )
        accepted = []
        for span in spans:
            if all(span.end <= a.start or span.start >= a.end for a in accepted):
                accepted.append(span)
        return accepted

    def encrypt(self, text: str, min_score: float | None = None) -> tuple[str, dict[str, int]]:
        """Return (tokenized_text, counts_per_entity) with PII sealed into tokens."""
        threshold = self.settings.min_score if min_score is None else min_score
        results = self.analyzer.analyze(
            text=text,
            entities=list(self.settings.entities),
            language=self.settings.language,
        )
        accepted = self._accepted_spans(results, threshold)

        counts: dict[str, int] = {}
        parts: list[str] = []
        cursor = 0
        for span in accepted:
            parts.append(text[cursor:span.start])
            payload = self.crypto.encrypt_value(text[span.start:span.end])
            entity = _span_entity_type(span)
            parts.append(f"{payload}{SUFFIX}")
            counts[entity] = counts.get(entity, 0) + 1
            cursor = span.end
        parts.append(text[cursor:])

        return "".join(parts), counts

    def _token_spans(self, text: str) -> list[tuple[int, int, str]]:
        """Locate every token (current and legacy) with its base64 payload.

        Returns ``(start, end, payload)`` tuples in text order. If a candidate
        overlaps an earlier-accepted one it is dropped, so a legacy
        ``[[PII:…]]`` token always wins over a current-format match nested in
        its payload.
        """
        candidates: list[tuple[int, int, str]] = []
        for m in TOKEN_RE.finditer(text):
            # strip the literal "-pii" suffix -> bare base64 payload
            candidates.append((m.start(), m.end(), text[m.start():m.end() - len(SUFFIX)]))
        for m in LEGACY_TOKEN_RE.finditer(text):
            candidates.append((m.start(), m.end(), m.group(2)))
        candidates.sort(key=lambda c: (c[0], c[1]))

        accepted: list[tuple[int, int, str]] = []
        last_end = -1
        for start, end, payload in candidates:
            if start < last_end:
                continue
            accepted.append((start, end, payload))
            last_end = end
        return accepted

    def decrypt(self, text: str) -> tuple[str, int, int]:
        """Return (restored_text, restored_count, failed_count).

        Handles current ``<payload>-pii`` tokens and legacy
        ``[[PII:<TYPE>:<payload>]]`` tokens in a single pass.
        """
        parts: list[str] = []
        restored = 0
        failed = 0
        cursor = 0

        for start, end, payload in self._token_spans(text):
            parts.append(text[cursor:start])
            try:
                parts.append(self.crypto.decrypt_value(payload))
                restored += 1
            except ValueError:
                # Never destroy data: leave the undecryptable token in place.
                parts.append(text[start:end])
                failed += 1
            cursor = end
        parts.append(text[cursor:])

        return "".join(parts), restored, failed
