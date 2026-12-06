# Identity Guard — API Reference

- **Base URL:** `http://<host>:8844`
- **Interactive docs (Swagger UI):** `http://<host>:8844/docs` (enabled by default; set `EXPOSE_DOCS=false` to disable)
- **Content type:** `application/json` (request and response)
- **Auth:** `X-API-Key: <key>` header **or** `Authorization: Bearer <key>`

Every response includes an `X-Request-ID` header for log correlation.

---

## Authentication

| Item | Detail |
|---|---|
| Scheme | Static API key (service-side configured, comma-separated list) |
| Header A | `X-API-Key: <api-key>` |
| Header B | `Authorization: Bearer <api-key>` (either header works; if both are present, `X-API-Key` wins) |
| Failure | `401 Unauthorized` with body `{"detail":"Invalid or missing API key"}` and header `WWW-Authenticate: ApiKey` |
| Notes | Comparison is constant-time. `/health` and `/` are **not** authenticated. |

---

## Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | – | Liveness/readiness probe |
| `GET` | `/` | – | Service info + endpoint index |
| `POST` | `/v1/encrypt` | ✅ | Replace PII entities with encrypted tokens |
| `POST` | `/v1/decrypt` | ✅ | Restore original PII values from tokens |

---

### `GET /health`

No auth. Used by Docker's healthcheck and by load balancers.

**`200`**
```json
{
  "service": "identity-guard",
  "version": "1.0.0",
  "status": "ok",
  "presidio_analyzer": "2.2.366"
}
```

> The response contains no secrets and no configuration values — only identity
> and liveness info.

---

### `GET /`

No auth. Human/machine-oriented index of the API.

**`200`**
```json
{
  "service": "identity-guard",
  "version": "1.0.0",
  "status": "ok",
  "presidio_analyzer": "2.2.366",
  "endpoints": {
    "health": "GET /health",
    "encrypt": "POST /v1/encrypt",
    "decrypt": "POST /v1/decrypt",
    "docs": "/docs"
  }
}
```

> When `EXPOSE_DOCS=false`, the `docs` entry reads
> `disabled (EXPOSE_DOCS=false)` instead.

---

### `POST /v1/encrypt`

Detects PII entities in `text` and replaces each with an encrypted token.
The output is **identical to the input except for the PII spans**.

**Request body**

| Field | Type | Required | Constraints |
|---|---|---|---|
| `text` | string | ✅ | 1 – `MAX_TEXT_LENGTH` chars (default 1,000,000); must not already contain PII tokens (`…-pii` or legacy `[[PII:…]]`) |
| `min_score` | float | – | `0 ≤ min_score ≤ 1`; per-request override of the detection confidence threshold (default: `MIN_SCORE`, 0.5) |

**`200` response**

| Field | Type | Description |
|---|---|---|
| `text` | string | Sanitized text with PII spans replaced by `<payload>-pii` tokens |
| `entity_count` | int | Total number of PII entities sealed |
| `detected` | object | Map of entity type → count, e.g. `{"PERSON":1,"US_SSN":1}` |

```json
{
  "text": "My name is zG1…-pii and my phone is Qw3…-pii. My SSN is Rt8…-pii.",
  "entity_count": 3,
  "detected": { "PERSON": 1, "PHONE_NUMBER": 1, "US_SSN": 1 }
}
```

**`400`** — `{"detail":"Input already contains PII tokens..."}` — the input
already contains PII tokens (`…-pii` or legacy `[[PII:…]]`); call `/v1/decrypt`
first. This guard exists to prevent irreversible double-encryption.

**Example**

```bash
curl -s http://localhost:8844/v1/encrypt \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{"text": "My name is John Smith and my phone is 1-404-468-0678."}'
```

---

### `POST /v1/decrypt`

Replaces every `<payload>-pii` token with its original value. Legacy
`[[PII:TYPE:payload]]` tokens from earlier versions are still accepted.
Decryption is **stateless and type-agnostic** — only the shared `CRYPTO_KEY`
is needed, so any instance can restore tokens produced by any other.

**Request body**

| Field | Type | Required |
|---|---|---|
| `text` | string | ✅ (may contain zero, one or many tokens) |

**`200` response**

| Field | Type | Description |
|---|---|---|
| `text` | string | Restored text |
| `restored_count` | int | Tokens successfully decrypted |
| `failed_count` | int | Tokens that could not be decrypted (wrong key / corruption). **They are left in the output unchanged** — no data loss |

```json
{
  "text": "Sure! Call John Smith at 1-404-468-0678 today.",
  "restored_count": 2,
  "failed_count": 0
}
```

**Example**

```bash
curl -s http://localhost:8844/v1/decrypt \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{"text": "Sure! Call zG1…-pii at Qw3…-pii today."}'
```

---

## Token format

```
<payload>-pii
```

| Part | Meaning |
|---|---|
| `payload` | urlsafe base64 (no padding), `[A-Za-z0-9_-]{39,}` = `12-byte nonce ‖ AES-256-GCM ciphertext ‖ 16-byte auth tag` (minimum 39 chars: a 1-byte value seals to 29 bytes → 39 base64 chars) |
| `-pii` | Literal suffix, case-sensitive — marks the string as a PII token |

The entity type is **not** part of the token; it is reported in the `detected`
map of the encrypt response.

**Legacy format** `[[PII:<ENTITY_TYPE>:<payload>]]` from earlier versions is
still accepted by `/v1/decrypt`, but `/v1/encrypt` always emits `<payload>-pii`.

Properties:

- Self-contained; safe to store, forward, log (but treat as sensitive).
- Non-deterministic: same plaintext → different token each time (fresh nonce).
- Tamper-evident: GCM authentication fails → token counts as `failed`.
- Keep tokens as standalone words — a token glued onto a longer identifier
  (e.g. `abczG1…-pii`) will not be recognized.

---

## Error reference

| HTTP | Body (`detail`) | Cause | Remedy |
|---|---|---|---|
| `400` | `Input already contains PII tokens...` | `/v1/encrypt` received already-tokenized text | Decrypt first, or send the original text |
| `401` | `Invalid or missing API key` | Missing/wrong `X-API-Key` or `Authorization` | Send a valid key from the service's `API_KEY` list |
| `413` | `Text exceeds the maximum allowed length...` | `text` longer than `MAX_TEXT_LENGTH` | Split the payload or ask admin to raise the limit |
| `422` | array of validation errors | Malformed JSON, missing `text`, `min_score` out of range | Fix the request per the `detail` array |

`200` with `failed_count > 0` (decrypt) is **not** an HTTP error: tokens were
sealed with a different `CRYPTO_KEY` (or corrupted) and are preserved in the
output. Alert on it (see [ADMIN_OPS.md](ADMIN_OPS.md#6-runbooks)).

---

## Limits & behavior notes

| Item | Value |
|---|---|
| Max text length per request | `MAX_TEXT_LENGTH` (default 1,000,000 chars) |
| Detection language | `PII_LANGUAGE` (default `en`) |
| Entities detected | `PII_ENTITIES` (default 10 types, see `.env.example`) |
| Default confidence threshold | `MIN_SCORE` (default 0.5), overridable per request |
| Concurrency | Single worker per container; scale by replicas (stateless) |

## Versioning

Current: **v1** (path-prefixed `/v1/*`). Breaking changes will be introduced
as `/v2/*` with a deprecation window announced in the service's release notes.
`GET /` and `GET /health` expose the running version.
