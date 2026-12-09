# Identity Guard 1.0

PII guard for LLM traffic: **encrypt PII entities out of text before it leaves
your perimeter**, send the clean text to your LLM provider, then **decrypt the
PII back** after the LLM responds. Nothing containing raw PII ever crosses the
API boundary into the model provider.

- **Detection** — [Microsoft Presidio](https://github.com/microsoft/presidio) (latest, `presidio-analyzer 2.2.366`)
- **Encryption** — AES-256-GCM (authenticated, tamper-evident), one token per PII value
- **API** — FastAPI, API-key protected, Docker Compose, external port **8844**

## How it works

```
"John Smith called from 1-404-468-0679. SSN 257-01-9529."
        │  POST /v1/encrypt
        ▼
"zG1…-pii called from Qw3…-pii. SSN Rt8…-pii."
        │  → sent to the LLM provider (no raw PII inside)
        ▼
LLM response containing the tokens
        │  POST /v1/decrypt
        ▼
"John Smith called from 1-404-468-0678. SSN 257-01-9529."   (original PII restored)
```

Every token is self-contained: `<payload>-pii`, where the payload is
urlsafe-base64 of an AES-256-GCM ciphertext of the original value;
the entity type is reported in the `detected` map of the encrypt response.
Decryption is stateless — any instance of the service that shares the same
`CRYPTO_KEY` can restore tokens produced by any other. Legacy
`[[PII:TYPE:payload]]` tokens from earlier versions still decrypt.

## Quick start

```bash
cd IDENTITY_GUARD
cp .env.example .env          # then fill in CRYPTO_KEY and API_KEY
docker compose up -d --build
curl -s http://localhost:8844/health
```

Full steps: see **[INSTALLATION.md](INSTALLATION.md)**.

**Azure (no Docker, GitHub-driven).** Deploy to Azure Web App Service from
GitHub with the secrets in Azure Key Vault — see
**[AZURE_DEPLOYMENT.md](AZURE_DEPLOYMENT.md)**, and for the secure GitHub side
**[AZURE_GITHUB_SECRETS.md](AZURE_GITHUB_SECRETS.md)**.

## Documentation

| Document | For |
|---|---|
| [INSTALLATION.md](INSTALLATION.md) | Setting up the service (Docker, `.env`, first run) |
| [USER_GUIDE.md](USER_GUIDE.md) | Calling the API from applications / scripts |
| [ADMIN_OPS.md](ADMIN_OPS.md) | Admins & operators: keys, rotation, upgrades, monitoring, runbooks |
| [API.md](API.md) | Complete API reference (also live at `/docs` Swagger UI) |
| [AZURE_QUICKSTART.md](AZURE_QUICKSTART.md) | **Simple 6-step guide** to get the app live on Azure |
| [AZURE_DEPLOYMENT.md](AZURE_DEPLOYMENT.md) | Full Azure procedure: App Service (no Docker) via GitHub Actions + Key Vault |
| [AZURE_GITHUB_SECRETS.md](AZURE_GITHUB_SECRETS.md) | Storing secrets securely: what lives in GitHub vs. Key Vault (OIDC, no client secret) |

## Endpoints at a glance

| Method | Path | Auth | Purpose |
|---|---|---|---|
| `GET` | `/health` | none | Liveness/readiness probe |
| `GET` | `/` | none | Service info + endpoint index |
| `POST` | `/v1/encrypt` | API key | Replace PII entities with encrypted tokens |
| `POST` | `/v1/decrypt` | API key | Restore original PII values from tokens |

## Project layout

```
├── app/                  # FastAPI application
│   ├── main.py           #   app factory, routes, middleware
│   ├── pii.py            #   Presidio detection + token (de)serialization
│   ├── crypto.py         #   AES-256-GCM seal/unseal
│   ├── auth.py           #   API-key verification (constant-time compare)
│   ├── config.py         #   .env-driven settings
│   └── schemas.py        #   request/response models
├── identity_guard.py     # original reference implementation (not served)
├── Dockerfile
├── docker-compose.yml    # port 8844 -> 8000, healthcheck, log limits
├── requirements.txt      # pinned dependencies
├── .env.example          # configuration template
├── startup.sh            # Azure App Service startup: pip → spaCy model → uvicorn
├── .github/workflows/    # azure-appservice-deploy.yml (OIDC → Key Vault → deploy → smoke test)
├── AZURE_QUICKSTART.md   # simple 6-step Azure deployment guide
├── AZURE_DEPLOYMENT.md   # Azure App Service deployment procedure (no Docker)
├── AZURE_GITHUB_SECRETS.md  # secure GitHub secrets design (OIDC, no client secret)
├── Identity_Guard_Azure_Deployment.pptx  # Azure deployment presentation (10 slides)
├── azure_presentation.txt     # speaker notes for the Azure deck
└── scripts/              # azure_bootstrap.sh, azure_slides.py, make_azure_pptx.py, deck_lib.py
```
