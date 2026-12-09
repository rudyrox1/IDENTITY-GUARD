# Identity Guard — Azure App Service Deployment

Run Identity Guard on **Azure Web App Service (Linux, Python)** — **no Docker
image**. Code is deployed from **GitHub** via **GitHub Actions**, and every
secret that lives in `.env` locally lives in **Azure Key Vault** in the cloud.
The app code itself is **unchanged**: it reads `CRYPTO_KEY`, `API_KEY`, … from
environment variables, and that is exactly what App Service provides.

> **Secrets rule (read first):** the actual keys never touch GitHub. Key Vault
> is the source of truth. GitHub stores only **six IDs/names** (client id,
> tenant id, subscription id, resource group, web app name, vault name) and
> authenticates to Azure with a **federated OIDC credential** — no client
> secret at all. Full rationale and hardening: **[AZURE_GITHUB_SECRETS.md](AZURE_GITHUB_SECRETS.md)**.

---

## 1. Architecture

```
                       ┌──────────────────────────────────────────────────────┐
                       │                     Azure                            │
                       │                                                      │
   ┌────────────┐ push ┌──────────────┐ OIDC  ┌──────────────┐ app settings │
   │   GitHub   │──────▶│   GitHub     │──────▶│  Azure Key   │─────────────▶│
   │  repo +    │       │   Actions    │ token │   Vault      │  env vars    │
   │  workflow  │       │  (no client  │       │ CRYPTO_KEY   │              │
   └────────────┘       │   secret)    │       │ API_KEY ...  │ ┌───────────▶│ App Service
       ▲                └──────────────┘       └──────▲───────┘ │  ┌────────│  (Linux, Py 3.12)
       │ deploy                                     │ read     │  │        │  startup.sh
       └─────────────────────────────────────────────┴──────────┘  │ uvicorn│  (workers=1)
                                                                    └────────│  :PORT
                                                                             ▼
                                                                     https://<app>.azurewebsites.net
```

Secrets flow: **Key Vault → (GitHub Actions, at deploy time) → App Service app
settings → environment variables → `app/config.py`**. The app never reads a
`.env` file in the cloud; `load_dotenv()` is a harmless no-op there.

## 2. What changes vs. the local (Docker) deployment

| Concern | Local (Docker Compose) | Azure (this doc) |
|---|---|---|
| Runtime | container built from `Dockerfile` | App Service Linux, Python 3.12 |
| Startup | compose `up` | **App Command Line** → `bash /home/site/wwwroot/startup.sh` (pip + spaCy model + uvicorn); Oryx `wsgi.py` detection kept as a fallback |
| Secrets | `.env` file on the host | Key Vault → app settings (env vars) |
| Deploy | `docker compose up -d --build` | push to `main` → GitHub Actions zip-deploy |
| Health | compose healthcheck | `GET /health` + CI smoke test |

## 3. Prerequisites

- An Azure subscription with a resource plan budget (a **B1** plan works; **S1**
  recommended — the spaCy `en_core_web_lg` model needs ~1 GB RAM per worker,
  and we run `workers=1`).
- **Azure CLI** installed and logged in: `az login`.
- A **GitHub account** (repo) — the code is not a git repository yet, see step 1.
- ~15 minutes of setup. After that, every deploy is a `git push`.

## 4. Step 0 — Your two keys

You need values for `CRYPTO_KEY` and `API_KEY` (the other six settings have
sane defaults). Either:

- **Generate them now** and keep them for `seed`:
  ```bash
  openssl rand -hex 32   # → CRYPTO_KEY
  openssl rand -hex 32   # → API_KEY  (share this one with your API clients)
  ```
- or let step 5 (`seed`) generate them into Key Vault directly. If you already
  have a local `.env` with working values, `seed` copies them over — same
  `CRYPTO_KEY` means tokens encrypted locally still decrypt in the cloud.

## 5. Step 1 — Push the code to GitHub

```bash
cd /path/to/IDENTITY_GUARD
git init
git add .gitignore README.md .env.example app/ requirements.txt \
        docker-compose.yml Dockerfile .github/ scripts/ \
        startup.sh AZURE_DEPLOYMENT.md AZURE_GITHUB_SECRETS.md \
        API.md INSTALLATION.md USER_GUIDE.md ADMIN_OPS.md
# .env is NOT added — it is gitignored and holds live secrets
git commit -m "Identity Guard: app + Azure deployment package"
# Create the repo on GitHub (private) and push, default branch = main
git remote add origin git@github.com:OWNER/IDENTITY_GUARD.git
git push -u origin main
```

`AZURE_GITHUB_SECRETS.md` explains exactly what is safe in a repo and what is
not. **`.env` must never be committed.**

## 6. Step 2 — Create the Entra app + federated credential

1. In the **Entra (Azure AD) admin center**: *Identity → App registrations →
   New registration* → name `Identity Guard CI`.
2. Note the **Application (client) id** — that is `IG_CI_CLIENT_ID`.
   **Do not create a client secret** — the federated credential replaces it.
3. Grant it the right to read secrets (the bootstrap script does this, but you
   can also do it in the portal: *Key Vault → Identity → add `Key Vault
   Secrets User` on the vault).
4. The GitHub Actions OIDC trust (federated credential) is registered on
   **this app** — not on a managed identity. The bootstrap script does it in
   one command: `federate` (Step 4 below).

## 7. Step 3 — Provision Azure (one command)

```bash
export IG_CI_CLIENT_ID=<the client id from step 2>
bash scripts/azure_bootstrap.sh create-all
```

This creates: the resource group `ig-azure-rg` (override: `IG_RESOURCE_GROUP`,
`IG_LOCATION`, `IG_SKU`), the App Service plan, the Linux web app
`ig-identityguard` with `PYTHON_VERSION=3.12` and the App Command Line
(`appCommandLine`) set to `bash /home/site/wwwroot/startup.sh`, a
**tenant-restricted** Key Vault `ig-identityguard-kv` with
**soft-delete (90 d) + purge protection**, and the
**`Key Vault Secrets User`** role assignment for your CI client id.

Names are stable by default; if the web app name is already taken globally,
re-run with `IG_WEBAPP_NAME=ig-identityguard-XXXX`.

## 8. Step 4 — Seed the vault

```bash
# from the project dir (reads .env if present, generates otherwise):
bash scripts/azure_bootstrap.sh seed

# Register the GitHub Actions OIDC trust on the CI app. The subject must
# match EXACTLY what your repo's runner presents — for most repos today
# that is the @id form, e.g.
#   repo:rudyrox1@1234567/IDENTITY-GUARD@7654321:ref:refs/heads/main
# A failed CI login (AADSTS700213) prints the exact presented subject — copy it:
IG_SUBJECT='<exact subject>' bash scripts/azure_bootstrap.sh federate
# (legacy name-only form: IG_REPO=OWNER/IDENTITY_GUARD)
```

After `seed`, all 8 secrets exist in the vault. Key Vault forbids
underscores in secret names, so they use **hyphens**: `CRYPTO-KEY`, `API-KEY`,
`PII-ENTITIES`, `PII-LANGUAGE`, `MIN-SCORE`, `MAX-TEXT-LENGTH`, `LOG-LEVEL`,
`EXPOSE-DOCS`. The deploy workflow maps them back to the underscored names
the app reads as env vars — you never have to deal with the mapping.

## 9. Step 5 — Add GitHub secrets (IDs only)

GitHub → repo → **Settings → Secrets and variables → Actions → New repository
secret**. Add exactly these six — **none of them is a credential**:

| Secret | Value (from `az` / the script output) |
|---|---|
| `AZURE_CLIENT_ID` | the Entra app client id |
| `AZURE_TENANT_ID` | `az account show --query tenantId -o tsv` |
| `AZURE_SUBSCRIPTION_ID` | `az account show --query id -o tsv` |
| `AZURE_RESOURCE_GROUP` | `ig-azure-rg` (or your override) |
| `AZURE_WEBAPP_NAME` | `ig-identityguard` (or your override) |
| `AZURE_KEYVAULT_NAME` | `ig-identityguard-kv` (or your override) |

That is the complete set of Azure material GitHub ever holds. See
[AZURE_GITHUB_SECRETS.md](AZURE_GITHUB_SECRETS.md) for the threat model behind
this design and the client-secret fallback (not recommended).

## 10. Step 6 — First deploy

- The workflow **`.github/workflows/azure-appservice-deploy.yml`** runs on
  `push` to `main` and on manual **Run workflow**.
- Watch the run: **login → read Key Vault → push app settings → zip-deploy →
  smoke test**.
- **First boot is slow** — the spaCy model `en_core_web_lg` (~400 MB) is
  downloaded once per container (logged by `startup.sh` as
  `==> downloading spaCy model ...`). The CI smoke test polls `/health` for
  up to ~12 minutes. Subsequent restarts are fast: `startup.sh` installs
  everything into a persistent venv (`antenv`) under `/home/site/wwwroot`,
  and only `/home` survives a container restart.

## 11. Step 7 — Verify

```bash
BASE=https://ig-identityguard.azurewebsites.net
KEY=<your API_KEY>        # from Key Vault: az keyvault secret show ... --name API-KEY

curl -s $BASE/health
curl -s -X POST $BASE/v1/encrypt -H 'Content-Type: application/json' \
     -H "X-API-Key: $KEY" \
     -d '{"text":"My name is John Smith and my phone is 1-404-468-0678."}'
# → "text" carries …-pii tokens; "detected" shows PERSON + PHONE_NUMBER
```

The CI run already did this end-to-end (including the decrypt round-trip and
the 401 checks) — a green run *is* the verification.

## 12. Day-2 operations

**Rotate `API_KEY` (zero downtime).** `API_KEY` accepts a comma-separated
list: append the new key → deploy → switch clients → drop the old key.
Scripted:

```bash
bash scripts/azure_bootstrap.sh rotate api    # appends, prints the exact steps
```

**Rotate `CRYPTO_KEY`.**

```bash
bash scripts/azure_bootstrap.sh rotate crypto
```

⚠ Tokens encrypted under the old key become undecryptable (they will surface
as `failed_count > 0`). Only rotate when no in-flight tokens matter, and
re-encrypt anything you need to keep.

**Disable the public docs in production:**

```bash
az webapp config appsettings set -g ig-azure-rg -n ig-identityguard \
  --settings EXPOSE_DOCS=false
```

Then re-run a deploy (or restart the app) to pick it up.

**Scaling.** `workers=1` is deliberate — the spaCy model lives in-process, and
N workers = N copies in RAM. Scale by adding instances (App Service auto-scale)
or a second app + Front Door, not by raising workers on a small plan.

**Monitoring.** App Service logs: *Diagnostic settings* → Stream Logs /
Application Insights. Application logs are JSON to stdout; PII bodies are never
logged.

**Teardown.**

```bash
bash scripts/azure_bootstrap.sh destroy      # deletes the resource group
```

## 13. Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| Site shows the Azure welcome page (`hostingstart…`, `Server: gunicorn`), `/health` never comes up, or the app log shows `ModuleNotFoundError: No module named 'uvicorn'` | The site ran its **default Oryx framework detection** instead of our code — the **App Command Line was empty**, so Oryx auto-picked an entry file and the dependencies were never installed for that path. **Fix (in the workflow):** the deploy step's `startup-command` input sets the site's **App Command Line** (`appCommandLine`) to `bash /home/site/wwwroot/startup.sh`; Oryx honors it with *full precedence* and skips framework detection entirely. `startup.sh` creates a persistent venv (`antenv` under `/home/site/wwwroot`), runs `pip install -r requirements.txt` in it, ensures the spaCy model, then runs `uvicorn app.main:app` from that venv (the venv lives under `/home`, which is the only part of the site that survives a container restart — so restarts are fast); `restart: true` recycles the site so the new command takes effect within the smoke-test window. `create-all` sets the same `appCommandLine` (via `az rest` PATCH) so a freshly created app also boots correctly. To diagnose a repeat: portal *Log stream* should show `==> Identity Guard boot` — if it doesn't, the App Command Line was cleared or overwritten; check it with `az rest --url "subscriptions/<sub-id>/resourceGroups/ig-azure-rg/providers/Microsoft.Web/sites/ig-identityguard" --query properties.appCommandLine -o tsv` (expect `bash /home/site/wwwroot/startup.sh`) or the portal *Configuration → App command line*. `wsgi.py` + `gunicorn.conf.py` remain as a fallback only: if the command line is ever cleared, Oryx's "Flask detection" finds `wsgi.py` → `gunicorn wsgi:app` with ASGI workers. If `python -m spacy download` fails on a B1 it may be the site disk quota — step up to S1 or use `en_core_web_sm`. |
| 503 / timeout on first call | First boot downloading the spaCy model — wait; `startup.sh` logs each phase. Check *Console* logs in the portal. |
| `Missing required environment variable 'CRYPTO_KEY'` | App settings not pushed — run the workflow again, or check the `Push Key Vault values` step for RBAC errors. |
| 401 on every call | `API_KEY` app setting is empty or the header is wrong (`X-API-Key` or `Authorization: Bearer`). |
| `The client ... does not have permission to perform action 'Microsoft.KeyVault/vaults/secrets/read'` | RBAC role missing — `create-all` (or add `Key Vault Secrets User` on the vault for the CI client). |
| Deployment stuck, app never healthy | Portal → *App Service → Diagnostics → Console* shows the `startup.sh` phases; a pip failure prints its own traceback. |
| `AADSTS700213 … presented assertion subject` in the login step | The federated credential's subject doesn't match what GitHub presents (AAD matches exactly). The error prints the correct subject — delete the FIC **by GUID** (`az ad app federated-credential list --id <client id> --query "[?name=='ig-github-actions-main'].id" -o tsv`, then `az ad app federated-credential delete --id <client id> --federated-credential-id <that GUID>`) and re-run `federate` with `IG_SUBJECT=<that string>`. |
| `AuthorizationFailed … 'Microsoft.Web/sites/config/list'` at *Push Key Vault values* | CI client is missing **Contributor** on the resource group (`App Service Contributor` is the narrower equivalent). `az role assignment list --scope ig-azure-rg --assignee <client id> --query "[].roleDefinitionName" -o table` to confirm; then `az role assignment create --assignee <client id> --role "Contributor" --scope ig-azure-rg`. Wait 1–2 min (Entra propagation), re-run the workflow. |
| Cold start after idle | Free/Basic plans can throttle; on B1/S1 check *Scale out* and the plan's CPU% (100% sustained → step up a tier). |

## 14. New files introduced by this deployment

| File | Purpose |
|---|---|
| `startup.sh` | **The boot path** — set as the App Command Line (`appCommandLine`): persistent venv `antenv` under `/home` → pip install → spaCy model (persists across restarts) → `uvicorn app.main:app` on `$PORT` (workers=1) |
| `wsgi.py` | Fallback only — if the App Command Line is ever cleared, Oryx's "Flask detection" finds this → `gunicorn wsgi:app`; pre-downloads the spaCy model, then exposes the FastAPI app |
| `gunicorn.conf.py` | Fallback only — makes gunicorn workers ASGI (`uvicorn.workers.UvicornWorker`, `workers=1`) for the `wsgi.py` path |
| `.github/workflows/azure-appservice-deploy.yml` | OIDC login → Key Vault → app settings → zip deploy → smoke test |
| `scripts/azure_bootstrap.sh` | `create-all` / `seed` / `rotate` / `federate` / `status` / `destroy` |
| `AZURE_DEPLOYMENT.md` | this procedure |
| `AZURE_GITHUB_SECRETS.md` | how GitHub stays credential-free (OIDC), hardening, rotation runbook |
| `Identity_Guard_Azure_Deployment.pptx` | presentation of this deployment |
| `azure_presentation.txt` | speaker notes for the above |
