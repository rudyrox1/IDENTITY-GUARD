# Identity Guard — Installation Guide

Prerequisites: **Docker** (20.10+) with the **Docker Compose** plugin (v2+).
No Python installation is required — the service runs entirely in a container.

---

## 1. Get the code

```bash
cd IDENTITY_GUARD
ls   # you should see: app/  Dockerfile  docker-compose.yml  requirements.txt  .env.example
```

## 2. Create your configuration

Copy the template and fill in the two **required** secrets:

```bash
cp .env.example .env
```

Generate the two keys (any of these work):

```bash
openssl rand -hex 32        # -> 64-char hex string
# or
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Edit `.env`:

```ini
# AES-256 key used to encrypt/decrypt PII values.
# Anyone who has this key can decrypt every token it ever produced.
# Store it in your secrets manager; NEVER commit it.
CRYPTO_KEY=<paste the key you generated>

# One or more comma-separated API keys accepted by the service.
# Multiple keys enable zero-downtime rotation.
API_KEY=<paste one or more keys, comma-separated>
```

All other variables are optional — defaults are shown in `.env.example`
and documented in [ADMIN_OPS.md](ADMIN_OPS.md#configuration-reference).

> **Key derivation note:** a 64-character hex string is used as-is (32 bytes);
> any other string is stretched to 32 bytes with SHA-256.

## 3. Build and start

```bash
docker compose up -d --build
```

First build downloads the Python dependencies and the spaCy NLP model
(`en_core_web_lg`, ~600 MB) used by Presidio, so it takes a few minutes.
Track progress with:

```bash
docker compose logs -f
```

The service is ready when the log shows:

```
Identity Guard ready: entities=PERSON,US_SSN,... language=en min_score=0.5 api_keys_configured=1
```

## 4. Verify the installation

```bash
# 1) Health probe (no auth)
curl -s http://localhost:8844/health
# -> {"service":"identity-guard","version":"1.0.0","status":"ok", ...}

# 2) Encrypt — replace PII with tokens
curl -s http://localhost:8844/v1/encrypt \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{"text": "My name is John Smith and my phone is 1-404-468-0678."}'
# -> {"text":"My name is zG1…-pii and my phone is Qw3…-pii.", "entity_count":2, ...}

# 3) Decrypt — restore the PII (round trip)
#    Feed the "text" from step 2 back in:
curl -s http://localhost:8844/v1/decrypt \
  -H "Content-Type: application/json" \
  -H "X-API-Key: $API_KEY" \
  -d '{"text": "My name is zG1…-pii and my phone is Qw3…-pii."}'
# -> must return the original sentence with the PII restored
```

If you get HTTP **401**, the API key header is wrong or missing.
If you get HTTP **400** on encrypt, the input already contains PII tokens
(`…-pii` or legacy `[[PII:…]]`) — decrypt it first.

## 5. Open the API docs (interactive)

Open **http://localhost:8844/docs** in a browser (Swagger UI).
Set it in the *Authorize* field and try the endpoints live.

---

## Stopping the service

```bash
docker compose down          # stop & remove containers (keeps the image)
docker compose down --rmi local --remove-orphans   # also delete the image
```

## Upgrading to a new release

```bash
git pull                      # (if under version control) or copy new files
docker compose up -d --build  # rebuilds the image, re-creates the container
```

Tokens produced before the upgrade remain decryptable **as long as the
`CRYPTO_KEY` does not change** — encryption is independent of the Presidio
version. See [ADMIN_OPS.md](ADMIN_OPS.md#upgrading-presidio--dependencies) for details.

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `port is already allocated` on `up` | Another process owns 8844 — `sudo lsof -i :8844`, stop it or change the external port in `docker-compose.yml` |
| Container restarts in a loop, log: `Missing required environment variable 'CRYPTO_KEY'` (or `API_KEY`) | `.env` missing/incomplete — fix `.env`, then `docker compose up -d --force-recreate` |
| `401 Invalid or missing API key` | Key not sent, wrong key, or trailing whitespace issues when copied. Send `X-API-Key: <key>` or `Authorization: Bearer <key>` |
| `413 Text exceeds the maximum allowed length` | Lower `MAX_TEXT_LENGTH` was set in `.env`; raise it or split the payload |
| `400 Input already contains PII tokens` | Encrypting text that already has PII tokens (`…-pii` or legacy `[[PII:…]]`); run `/v1/decrypt` first |
| `failed_count > 0` on decrypt | A token was produced with a **different `CRYPTO_KEY`** (or was corrupted). The token is left in the output — no data loss |
| First request is slow (several seconds) | Normal on first call after startup — Presidio warms up its recognizers |
| `docker compose` not found | Use `docker-compose` (v1) or install the Compose plugin |

## File locations

| Path | Purpose |
|---|---|
| `.env` | **Live configuration** (never commit it) |
| `.env.example` | Template with all variables documented |
| `docker-compose.yml` | Service definition, port map `8844 → 8000` |
| `Dockerfile` | Image build (Python 3.12, Presidio, spaCy model) |
| `requirements.txt` | Pinned dependency versions |
| `app/` | Application source code |
