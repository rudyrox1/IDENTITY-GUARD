# Identity Guard — Admin & Ops Guide

For people who **own, run, or operate** the Identity Guard service.
(Developers calling the API → [USER_GUIDE.md](USER_GUIDE.md). First setup → [INSTALLATION.md](INSTALLATION.md).)

---

## 1. Architecture in one paragraph

A single stateless FastAPI process (uvicorn, 1 worker) detects PII with
Microsoft Presidio (spaCy NLP + regex recognizers), seals each value with
AES-256-GCM under a key derived from `CRYPTO_KEY`, and wraps it in a
`<payload>-pii` token. There is **no database and no local state**:
the only secret that matters is `CRYPTO_KEY` (plus the accepted `API_KEY`s).
Any instance with the same `CRYPTO_KEY` can decrypt any token — which makes
horizontal scaling, failover and disaster recovery trivial (see §7).

## 2. Configuration reference

All configuration comes from environment variables (via `.env` in Docker).
The service **fails fast at boot** if a required variable is missing.

| Variable | Required | Default | Description |
|---|---|---|---|
| `CRYPTO_KEY` | ✅ | — | AES-256 key material. A 64-char hex string is used as-is (32 bytes); any other string is SHA-256'd to 32 bytes. **Changing it orphans every token ever produced** (see §4.3) |
| `API_KEY` | ✅ | — | One or more comma-separated API keys accepted on protected endpoints. Multiple keys = zero-downtime rotation |
| `PII_ENTITIES` | – | `PERSON,US_SSN,LOCATION,PHONE_NUMBER,EMAIL_ADDRESS,CREDIT_CARD,CRYPTO,IBAN_CODE,IP_ADDRESS,MAC_ADDRESS` | Comma-separated Presidio entity types to detect. Any valid Presidio type works (e.g. add `ANONYMOUS`, remove `CRYPTO`) |
| `PII_LANGUAGE` | – | `en` | Detection language passed to Presidio |
| `MIN_SCORE` | – | `0.5` | Default detection-confidence threshold. Callers can override per-request via `min_score` |
| `MAX_TEXT_LENGTH` | – | `1000000` | Max characters per request; larger payloads get HTTP `413` |
| `LOG_LEVEL` | – | `INFO` | Python log level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `EXPOSE_DOCS` | – | `true` | Serves Swagger UI at `/docs` and OpenAPI at `/openapi.json`. Set `false` in production unless behind a trusted network |

Runtime facts (not configurable):

| Fact | Value |
|---|---|
| External port (Docker) | **8844** → container port 8000 |
| Container user | `iguard` (uid 10001, non-root) |
| Workers | 1 (spaCy model lives in-process; scale by replicas, not workers) |
| Healthcheck | `GET /health` every 30 s, start window 120 s |
| Logs | JSON, json-file driver, 10 MB × 3 files per container |

## 3. Service lifecycle (day-2 commands)

```bash
cd IDENTITY_GUARD

docker compose up -d --build      # start (or upgrade) the service
docker compose ps                 # status; look for "healthy"
docker compose logs -f identity-guard
docker compose restart identity-guard
docker compose down               # stop (keeps image)
docker compose down --rmi local --remove-orphans   # stop + delete image

# Re-create after editing .env (required for config changes):
docker compose up -d --force-recreate
```

## 4. Key management

### 4.1 API key rotation (zero downtime)

`API_KEY` accepts a comma-separated list; every listed key is accepted.

1. Generate a new key: `openssl rand -hex 32`
2. Add it **alongside the old one**:
   `API_KEY=<old-key>,<new-key>`
3. `docker compose up -d --force-recreate`
4. Switch your clients to the new key.
5. Remove the old key from `API_KEY`, force-recreate again.

Comparison is constant-time; a wrong key gets a generic `401` (no key
fingerprinting in responses or logs).

### 4.2 CRYPTO_KEY handling

- Treat as a **top-tier secret** (it is the one key that decrypts *all* PII
  the service has ever sealed). Store in your secrets manager / vault; the
  `.env` file on disk must be protected (it is gitignored — keep it that way).
- Never log it, never put it in a URL, never commit it.
- It does **not** need to be rotated periodically — AES-256-GCM has no
  expiry — but rotate after suspected exposure (see 4.3 for the cost).

### 4.3 CRYPTO_KEY rotation (implications — read before touching it)

Rotation is possible but **destructive to old tokens**:

- Tokens sealed with the old key become **permanently undecryptable** under
  the new key. On `/v1/decrypt` they are left in place and reported in
  `failed_count` — no crash, but the original PII is unrecoverable.
- **Procedure if you must rotate:**
  1. Pick a maintenance window; freeze callers that may hold live tokens.
  2. Re-encrypt anything at risk: for any in-flight tokenized text, call
     `/v1/decrypt` (old key still active) → you get plaintext back.
  3. Set the new `CRYPTO_KEY` in `.env`, `docker compose up -d --force-recreate`.
  4. Verify with a fresh encrypt→decrypt round trip (INSTALLATION.md §4).
- If you have **no in-flight tokens** (e.g. before production use), rotation
  is free: just change the key and force-recreate.

## 5. Monitoring & logging

- **Liveness:** `GET /health` (unauthenticated). Docker Compose healthcheck
  runs this every 30 s; `docker compose ps` flips to `unhealthy` if it fails.
- **Request log** (structured, one JSON line per request):
  ```json
  {"ts":"2026-12-01T10:15:32Z","level":"INFO","event":"request","request_id":"…","method":"POST","path":"/v1/encrypt","status":200,"elapsed_ms":212}
  ```
  Every response also carries an `X-Request-ID` header — use it to correlate
  client logs with service logs.
- **Recommended alerts**
  - `docker compose ps` shows `unhealthy` or restart count increasing.
  - Sudden spike of HTTP `401` (client key misconfig) or `400` (double-encrypt bug in a caller).
  - Non-zero `failed_count` in decrypt responses (clients should log/alert; see USER_GUIDE §7).
  - Container disk usage — PII plaintext only ever exists in memory per request; nothing is written to disk.
- **What the service never logs:** request/response bodies (no PII in logs),
  API keys, the crypto key.

## 6. Runbooks

### 6.1 Service is down / unhealthy

```bash
docker compose ps                       # state + health
docker compose logs --tail 200 identity-guard
```

| Log symptom | Action |
|---|---|
| `Missing required environment variable 'CRYPTO_KEY'` / `'API_KEY'` | `.env` missing or truncated → restore it, `docker compose up -d --force-recreate` |
| `OSError` / spaCy import errors after an upgrade | Rebuild the image: `docker compose build --no-cache` then `up -d` |
| `port is already allocated` | `sudo lsof -i :8844`, free the port or change the mapping in `docker-compose.yml` |
| Container starts then dies repeatedly | Check host disk space; the image needs room for the spaCy model |

### 6.2 "Users report `failed_count > 0`"

1. Confirm all instances share the **same** `CRYPTO_KEY` (multi-instance deployments).
2. Confirm no key rotation happened since the tokens were produced.
3. If both hold, tokens were corrupted in transit — capture the request ID, ask the client to replay; treat as a transport bug, not a service bug.

### 6.3 "400 Input already contains PII tokens"

A caller sent already-encrypted text to `/v1/encrypt`. Fix the client (it must call `/v1/decrypt` first, or send the original text). This is by design — it prevents irreversible double-encryption.

### 6.4 "First request after boot is slow"

Normal: Presidio loads recognizers on first use. Subsequent requests are fast. If *every* request is slow, check host CPU/memory and that the container is `healthy`.

## 7. Scaling, failover & DR

- **Scale out:** run N replicas (e.g. `docker compose up -d --scale identity-guard=3`
  behind a load balancer, or in a cluster). The service is stateless —
  any replica can serve any request, and every replica with the same
  `CRYPTO_KEY` can decrypt every token.
- **Failover:** the only stateful artifact is the **`.env` (the two keys)**.
  Keep it in your secrets manager; a fresh machine + image + keys = a working
  service. There is no database to migrate.
- **Backup:** nothing to back up *except* `CRYPTO_KEY` and your accepted
  `API_KEY` set. Lose `CRYPTO_KEY` → every previously issued token is
  unrecoverable (mitigate by storing it in a vault with a recovery process).
- **Rebuild from scratch:** `git clone` → `cp .env.example .env` (restore
  keys from vault) → `docker compose up -d --build`.

## 8. Upgrading Presidio / dependencies

1. Bump the pins in `requirements.txt` (check the
   [Presidio release notes](https://github.com/microsoft/presidio/releases)
   for recognizer changes).
2. `docker compose build --no-cache && docker compose up -d`
3. Re-run the INSTALLATION.md §4 verification (health, encrypt, decrypt round trip).
4. **Token compatibility:** encryption is your own AES-256-GCM layer, *not*
   Presidio's — so **tokens keep decrypting across Presidio upgrades** as long
   as `CRYPTO_KEY` is unchanged. What *can* change across upgrades is
   **detection** (new/retired recognizers, different confidence scores):
   review entity-type renames and re-tune `PII_ENTITIES`/`MIN_SCORE` if
   your detection profile shifts.

## 9. Security posture (summary)

| Control | Status |
|---|---|
| PII plaintext in transit to LLM | Eliminated — replaced by sealed tokens |
| Encryption | AES-256-GCM (authenticated; tamper-evident, fresh 96-bit nonce per token) |
| API-key comparison | Constant-time (`hmac.compare_digest`) |
| No PII in logs | Request/response bodies are never logged |
| Container hardening | Non-root user, slim base image, no shell access to host |
| Double-encryption protection | `400` rejection on already-tokenized input |
| No data loss on decrypt failure | Failed tokens preserved in output, counted in `failed_count` |
| Secret hygiene | `.env` gitignored; docs never embed live keys |

**Known limitations:** detection is best-effort NLP (see USER_GUIDE §5); the
security boundary is "whatever Presidio detects" — for regulated workloads,
add an application-side denylist for known-critical identifiers you must
never leak.
