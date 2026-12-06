"""AES-256-GCM seal/unseal for PII values.

Each PII value is encrypted independently with a fresh random 96-bit nonce,
producing an authenticated (tamper-evident) ciphertext that is stored as the
payload of a ``<payload>-pii`` token (see ``app/pii.py``).

The key is derived from ``CRYPTO_KEY`` (read from ``.env``):
  * a 64-char hex string (``openssl rand -hex 32``) is used as-is (32 bytes),
  * any other string is stretched to 32 bytes with SHA-256.
"""
from __future__ import annotations

import base64
import hashlib
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

NONCE_BYTES = 12          # 96-bit nonce, recommended for AES-GCM
TAG_BYTES = 16            # GCM authentication tag length
MIN_CIPHERTEXT_BYTES = NONCE_BYTES + TAG_BYTES

_HEX_DIGITS = set("0123456789abcdefABCDEF")


def derive_key(secret: str) -> bytes:
    """Derive a deterministic 32-byte AES-256 key from the configured secret."""
    s = secret.strip()
    if len(s) == 64 and all(c in _HEX_DIGITS for c in s):
        return bytes.fromhex(s)
    raw = s.encode("utf-8")
    if len(raw) == 32:
        return raw
    return hashlib.sha256(raw).digest()


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


class CryptoService:
    """Encrypts and decrypts single PII values using AES-256-GCM."""

    def __init__(self, secret: str):
        key = derive_key(secret)
        if len(key) != 32:
            raise RuntimeError("Derived crypto key must be exactly 32 bytes.")
        self._key = key

    def encrypt_value(self, plaintext: str) -> str:
        """Return the urlsafe-base64 payload: nonce || ciphertext || tag."""
        nonce = os.urandom(NONCE_BYTES)
        ciphertext = AESGCM(self._key).encrypt(nonce, plaintext.encode("utf-8"), None)
        return _b64url_encode(nonce + ciphertext)

    def decrypt_value(self, payload: str) -> str:
        """Recover the original value; raises ValueError if the key or data is bad."""
        try:
            raw = _b64url_decode(payload)
        except Exception as exc:
            raise ValueError("Invalid token payload encoding.") from exc
        if len(raw) < MIN_CIPHERTEXT_BYTES:
            raise ValueError("Ciphertext is too short to be valid.")
        nonce, ciphertext = raw[:NONCE_BYTES], raw[NONCE_BYTES:]
        try:
            plaintext = AESGCM(self._key).decrypt(nonce, ciphertext, None)
        except Exception as exc:
            raise ValueError(
                "Decryption failed - wrong CRYPTO_KEY or corrupted token."
            ) from exc
        return plaintext.decode("utf-8")
