# Identity Guard — Azure Quickstart (simple guide)

Everything below is backed by code already in this repo:
`scripts/azure_bootstrap.sh` (provisioning), `startup.sh` (app boot on App
Service — the deploy sets it as the App Command Line: pip install + spaCy
model + uvicorn), `wsgi.py` + `gunicorn.conf.py` (fallback boot path, used
only if the command line is ever cleared), and
`.github/workflows/azure-appservice-deploy.yml` (deploy + smoke test).

The full detailed procedure (troubleshooting, rotation runbook, threat model)
is in [AZURE_DEPLOYMENT.md](AZURE_DEPLOYMENT.md) and
[AZURE_GITHUB_SECRETS.md](AZURE_GITHUB_SECRETS.md). Use this file just to go
from "nothing" to "live app" in ~15 minutes.

---

## Prerequisites

- An **Azure subscription** (a B1 App Service plan is enough; S1 recommended).
- **Azure CLI** installed and logged in → `az login`, then check:
  `az account show`
- A **GitHub account** with a (private) repo for this code.

---

## Step 1 — Push the code to GitHub

```bash
cd IDENTITY_GUARD
git init
git add .gitignore README.md .env.example app/ requirements.txt \
        docker-compose.yml Dockerfile .github/ scripts/ \
        startup.sh wsgi.py gunicorn.conf.py \
        API.md INSTALLATION.md USER_GUIDE.md ADMIN_OPS.md \
        AZURE_DEPLOYMENT.md AZURE_GITHUB_SECRETS.md AZURE_QUICKSTART.md
# .env is NOT added — it holds live secrets and is gitignored
git commit -m "Identity Guard: app + Azure deployment package"
git remote add origin git@github.com:OWNER/IDENTITY_GUARD.git
git push -u origin main        # branch name must be "main"
```

## Step 2 — Create an Entra app (NO secret)

Azure portal → **Entra ID → App registrations → New registration**:

- Name: `Identity Guard CI`
- Note down the **Application (client) id** — you need it for Step 3.
- **Do not create a client secret.** GitHub will authenticate with a
  federated OIDC credential instead — that's the whole point of this design.

## Step 3 — Create all Azure resources (one command)

From the project directory:

```bash
export IG_CI_CLIENT_ID=<the client id from Step 2>
bash scripts/azure_bootstrap.sh create-all
```

This creates everything with stable default names:

| Resource | Default name |
|---|---|
| Resource group | `ig-azure-rg` |
| App Service plan + web app (Linux, Python 3.12) | `ig-identityguard` |
| Key Vault (soft-delete + purge protection) | `ig-identityguard-kv` |

If the web app name is already taken, re-run with
`IG_WEBAPP_NAME=ig-identityguard-XXXX`.

## Step 4 — Put the keys in Key Vault + link GitHub

```bash
bash scripts/azure_bootstrap.sh seed          # 8 secrets into the vault

# federate: the subject must match EXACTLY what your repo's CI presents
# (case-sensitive). Copy it from the AADSTS700213 CI login error — it
# prints the "presented assertion subject", e.g.
#   repo:rudyrox1@1234567/IDENTITY-GUARD@7654321:ref:refs/heads/main
# (modern GitHub repos embed the numeric owner/repo ids):
IG_SUBJECT='repo:owner@<owner-id>/REPO@<repo-id>:ref:refs/heads/main' \
  bash scripts/azure_bootstrap.sh federate
```

- `seed` reads your local `.env` if it exists (so your local `CRYPTO_KEY`
  keeps working in the cloud); otherwise it generates fresh keys.
- `federate` registers your repo's GitHub Actions issuer/subject as a
  federated credential **on the CI Entra app from Step 2** — this is what
  lets CI log in to Azure without any secret.
- Repos whose runner tokens use the legacy name-only subject can use
  `IG_REPO=OWNER/IDENTITY_GUARD` instead. If login fails with
  `AADSTS700213`, the error prints the exact subject — delete the old
  credential **by GUID** (`az ad app federated-credential list --id <client id>
  --query "[?name=='ig-github-actions-main'].id" -o tsv`, then
  `az ad app federated-credential delete --id <client id>
  --federated-credential-id <that GUID>`) and re-run `federate` with
  `IG_SUBJECT=<that string>`.

If you need your API key later:

```bash
az keyvault secret show --vault-name ig-identityguard-kv \
  --name API-KEY --query value -o tsv
```

## Step 5 — Add 6 secrets to GitHub (IDs only, no credentials)

GitHub → repo → **Settings → Secrets and variables → Actions** → add:

| Secret | Value |
|---|---|
| `AZURE_CLIENT_ID` | the client id from Step 2 |
| `AZURE_TENANT_ID` | `az account show --query tenantId -o tsv` |
| `AZURE_SUBSCRIPTION_ID` | `az account show --query id -o tsv` |
| `AZURE_RESOURCE_GROUP` | `ig-azure-rg` |
| `AZURE_WEBAPP_NAME` | `ig-identityguard` |
| `AZURE_KEYVAULT_NAME` | `ig-identityguard-kv` |

That is all GitHub ever holds about Azure. The real keys live only in
Key Vault.

## Step 6 — Deploy and verify

The workflow runs automatically on push to `main` (or click
**Actions → Run workflow**):

> login → read Key Vault → push app settings → zip deploy → smoke test

**The first run is slow (~10 min):** the app downloads the spaCy model once
(~400 MB, logged as `==> downloading spaCy model ...`). It is cached in a
persistent venv under `/home`, so only the FIRST boot per container is slow.
A **green run = a working app** — it already did an encrypt/decrypt
round-trip against the live URL.

Your public endpoint: `https://ig-identityguard.azurewebsites.net`

Quick manual check (any time):

```bash
BASE=https://ig-identityguard.azurewebsites.net
KEY=<your API key from Step 4>

curl -s $BASE/health        # → {"status":"ok",...}

curl -s -X POST $BASE/v1/encrypt -H 'Content-Type: application/json' \
     -H "X-API-Key: $KEY" \
     -d '{"text":"My name is John Smith and my phone is 1-404-468-0678."}'
# → "text" with …-pii tokens; "detected" shows PERSON + PHONE_NUMBER
```

---

## Day-2 (one command each)

```bash
bash scripts/azure_bootstrap.sh status          # see current state
bash scripts/azure_bootstrap.sh rotate api      # rotate API key, zero downtime
bash scripts/azure_bootstrap.sh rotate crypto   # rotate crypto key (breaks old tokens!)
bash scripts/azure_bootstrap.sh destroy         # delete everything
```

## Something went wrong?

- **503 on first call** → normal; model still downloading. Portal → *Log
  stream* shows `==> downloading spaCy model ...` (or the `startup.sh`
  phases).
- **Site shows the Azure welcome page** (`Server: gunicorn`) → Oryx ran its
  *default framework detection* because the **App Command Line was empty**.
  It must read `bash /home/site/wwwroot/startup.sh` — check portal
  *Configuration → App command line* (see [AZURE_DEPLOYMENT.md §13](AZURE_DEPLOYMENT.md)
  for the `az rest` one-liner). Re-running the deploy workflow sets it again
  (via the `startup-command` input) and restarts the site.
- **401 on every call** → `API_KEY` app setting missing/empty — re-run the
  workflow and check the "Push Key Vault values" step.
- **RBAC error in the CI log** → `create-all` assigns `Key Vault Secrets
  User`; re-run it.
- **`AADSTS700213` in the login step** → the federated credential's subject
  doesn't match what GitHub presents (AAD matches exactly). The error
  prints the right one — delete the old credential and re-run `federate`
  with `IG_SUBJECT=<that string>` (see Step 4).
- Full table: [AZURE_DEPLOYMENT.md §13](AZURE_DEPLOYMENT.md).
