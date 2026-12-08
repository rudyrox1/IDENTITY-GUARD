# Storing Secrets Securely — GitHub, Azure Key Vault, and OIDC

This document is the *why* behind the Azure deployment: **which secret lives
where, why, and what happens when it leaks.** It is the procedure for
"store things securely in GitHub" that `AZURE_DEPLOYMENT.md` references.

The one-sentence rule:

> **Secrets live in Azure Key Vault. GitHub stores only IDs and names — never
> credentials — and authenticates to Azure with a time-limited OIDC token.**

---

## 1. Threat model

What can actually go wrong in this setup?

| # | Threat | Where it hurts |
|---|---|---|
| T1 | A GitHub secret value leaks (ex-employee, repo compromise, GitHub breach) | Azure credentials exposed |
| T2 | A Key Vault secret value leaks | the app's crypto/API keys exposed |
| T3 | Someone who can *read* the CI pipeline dumps the environment | runtime keys exposed via logs |
| T4 | The repo is public or forked | `.env`-style secrets committed into history |
| T5 | A CI identity is over-privileged | one compromised step can do more than deploy |
| T6 | A deleted secret is needed later (audit, incident) | value gone forever |

The design below is the answer to each row.

## 2. Where each secret lives

| Secret | Stored in | Used by | Never stored in |
|---|---|---|---|
| `CRYPTO_KEY` (AES-256 key material) | **Key Vault** secret `CRYPTO-KEY` | the app (via env var) | GitHub, the repo, logs, this doc |
| `API_KEY` (client auth) | **Key Vault** secret `API-KEY` | the app (via env var) | GitHub, the repo, logs |
| `PII_ENTITIES`, `PII_LANGUAGE`, `MIN_SCORE`, `MAX_TEXT_LENGTH`, `LOG_LEVEL`, `EXPOSE_DOCS` | **Key Vault** (`PII-ENTITIES`, `PII-LANGUAGE`, …) | the app (via env var) | GitHub |
| `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | **GitHub** repo secrets | the Actions job (login) | — these are identifiers, not credentials |
| `AZURE_RESOURCE_GROUP`, `AZURE_WEBAPP_NAME`, `AZURE_KEYVAULT_NAME` | **GitHub** repo secrets | the Actions job (targeting) | — these are names |
| The OIDC trust itself | the **CI Entra app** (federated credential registered on the app) | Actions → Azure login | GitHub stores *nothing* for this |

Notes:

- **Key Vault secret names use hyphens, not underscores** (`CRYPTO-KEY`,
  `API_KEY` → `API-KEY`) because Key Vault rejects underscores server-side
  (`BadParameter`). `app/config.py` still reads `CRYPTO_KEY`, `API_KEY`, … —
  the *app settings* keep the underscore names. The only mapping is inside the
  deploy workflow (vault `X-Y` → env var `X_Y`); nothing else in the chain
  sees a renamed name.
- The six GitHub values are **not sensitive in a security sense** — they name
  things you own and could publish in a README. What they are *not* is
  credentials: with no client secret and no key, they cannot be used to sign
  into Azure. (If you consider them confidential for your org, use GitHub
  *environment* secrets scoped to a `production` environment instead of repo
  secrets — see §6.)

## 3. Why not a client secret? (the OIDC design)

The classic Azure login for CI is **client id + client secret + tenant id**,
with the client secret stored as a GitHub secret. That secret is a standing
credential: valid indefinitely, usable by anyone who reads it, from anywhere.
That is exactly threat T1, and there is no reason to accept it.

The modern design is a **federated OIDC credential** — the same mechanism
Microsoft's own docs recommend for GitHub Actions:

```
  GitHub Actions runner                          Azure (Entra ID)
  ───────────────────                             ────────────────
  1. asks Azure for a token as the CI Entra
     app (the client id in your GitHub secrets)
  2. presents: issuer = https://token.actions.githubusercontent.com
               subject = repo:owner@<owner-id>/REPO@<repo-id>:ref:refs/heads/main
               (legacy repos: repo:OWNER/REPO:ref:refs/heads/main)
                                        │
                                        ▼
  Azure: "a federated credential on the
  CI app matches issuer+subject"
                                        │
                                        ▼
  3. returns a ~1-hour Azure AD token to the job
```

Properties that make this safe:

- **Nothing secret is stored.** GitHub holds the client id (an identifier) and
  names; Azure holds the trust statement (issuer + subject). Neither side
  holds a key the other can be phished or leaked.
- **The token is short-lived** (~1 hour, per job) and scoped to the RBAC roles
  granted to the identity — here, *reading secrets on one vault* and
  *managing one web app*.
- **The trust is repo- and branch-scoped.** The federated credential subject
  pins the exact `repo:…:ref:refs/heads/main` string (modern repos:
  `repo:owner@<owner-id>/REPO@<repo-id>:ref:refs/heads/main`; legacy:
  `repo:OWNER/REPO:ref:refs/heads/main`). A fork of your repo gets a
  different subject and cannot mint tokens. (If you ever allow PRs from forks
  to run this workflow, tighten the trigger to `pull_request_target` or limit
  the role.)
- **Revocation is a single delete** — delete the federated credential and
  GitHub is locked out instantly, no secret rotation needed.
- **No long-lived secret to rotate.** There is nothing to rotate on the
  GitHub side; the `API_KEY`/`CRYPTO_KEY` rotation story lives in Key Vault
  (§7).

## 4. Step-by-step: the "store securely in GitHub" procedure

### 4.1 Keep the repo clean

1. `.env` is in `.gitignore` — verify with `git status --ignored`. It holds
   live `CRYPTO_KEY`/`API_KEY` and must never enter history.
2. If a secret ever was committed, treat it as compromised: rotate the key
   *first*, then scrub history (`git filter-repo`) — history rewriting does
   not un-leak what was already pushed to a fork.

### 4.2 Create the Entra app (the CI identity)

1. Entra admin center → *App registrations → New registration* →
   `Identity Guard CI` → note the **client id**.
2. **Do not create a certificate/secret.** If you do one by mistake, delete it
   — the whole point is that there is none to leak.
3. RBAC: assign **Key Vault Secrets User** on your vault, and
   **Contributor** (or *Web App Contributor*, or *App Service
   Plans Contributor* + web-app scope) on the resource group, to this client
   id. `create-all` in `scripts/azure_bootstrap.sh` does the vault side; add
   the web-app roles in the portal or:
   ```bash
   az role assignment create --assignee <CLIENT_ID> \
     --role "Contributor" --scope <RESOURCE_GROUP_ID> \
     --description "Identity Guard CI deploys the web app"
   ```

### 4.3 Create the federated credential

The trust is attached to the **Entra app** — not a managed identity (GitHub's
hosted runners have none). `Azure/login@v2` exchanges the GitHub token *as the
client id*, so the federated credential must live on that app:

```bash
# The subject must match EXACTLY what your repo's runner presents.
# A failed CI login (AADSTS700213) prints it — copy that string:
IG_CI_CLIENT_ID=<client id> \
IG_SUBJECT='repo:owner@<owner-id>/REPO@<repo-id>:ref:refs/heads/main' \
  bash scripts/azure_bootstrap.sh federate
# (legacy name-only form: IG_REPO=OWNER/IDENTITY_GUARD)
```

Under the hood (you must be the app's owner in the tenant), the script runs:

```bash
az ad app federated-credential create --id <CLIENT_ID> --parameters fic.json
# fic.json:
#   name      "ig-github-actions-main"
#   issuer    "https://token.actions.githubusercontent.com"
#   subject   "repo:owner@<owner-id>/REPO@<repo-id>:ref:refs/heads/main"
#             (legacy: "repo:OWNER/REPO:ref:refs/heads/main")
#   audiences ["api://AzureADTokenExchange"]
```

> **Wrong-object pitfall:** guides that show
> `az identity federated-credential create --identity <web app>` are targeting
> a *managed identity* — that credential can never match, because the CI token
> exchange is performed as the **app**, not as the identity. Use the
> `az ad app federated-credential` command group (or the script) instead.

### 4.4 Add the six GitHub secrets

Repo → **Settings → Secrets and variables → Actions → New repository secret**:

`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`,
`AZURE_RESOURCE_GROUP`, `AZURE_WEBAPP_NAME`, `AZURE_KEYVAULT_NAME`.

That is the complete set. There is no seventh — if a setup guide asks you for
a client secret, you are on the old path (§8 fallback).

### 4.5 Prove it without trusting it

- Run the workflow once and confirm the login step succeeds.
- Negative test: delete the federated credential → the login step must **fail**
  → recreate it. This proves the token really comes from the federation and
  not from some cached credential on the runner.

## 5. What CI can and cannot do (least privilege)

| Capability | How granted | Needed? |
|---|---|---|
| Read secrets on the vault | `Key Vault Secrets User` on the vault | yes |
| Write app settings + deploy the web app | `Web App Contributor` on the web app (preferred) or `Contributor` on the RG | yes |
| Manage the Key Vault itself (create/delete) | not granted | no — that is your local `az login` job |
| Manage other subscriptions | not granted | no |

Keep the CI client's role assignments limited to the *one* vault and the
*one* web app. The bootstrap script's `create-all` already scopes the vault
role to the vault's resource id, not the subscription.

## 6. GitHub-side hygiene

- **Private repo.** The code itself is fine to share, but a public repo plus a
  working workflow is a free deploy pipeline for attackers if the RBAC is
  ever widened. Private keeps that blast radius at zero.
- **Branch protection** on `main`: required status check = the deploy
  workflow; require PR review if you have collaborators.
- **Environment secrets instead of repo secrets** (optional hardening): create
  GitHub *environment* `production`, move the six secrets there, and gate the
  workflow with `environment: production`. You then get a mandatory review
  step and per-environment scoping.
- **Secrets never appear in logs** — GitHub auto-masks repo secrets in logs.
  **Key Vault values are different**: the workflow reads them with
  `az keyvault secret show` into *job environment variables* (`GITHUB_ENV`),
  and GitHub does **not** mask those. The discipline is in the workflow:
  never `echo` them, never interpolate them into `run:` text unquoted, never
  pass them to third-party actions. Our workflow only uses them server-side
  (the `az webapp config appsettings set` push, the smoke test's
  `X-API-Key` header).
- **Pin action versions** (`Azure/login@v2`, `Azure/webapps@v2`,
  `actions/checkout@v4`) and use **federated (ID-token-only)** login — no
  `creds` block, no client secret. (All true of the shipped workflow.)
- **Audit**: GitHub *Settings → Audit log* for secret access; Azure
  *Microsoft keyvault/secrets/read* in the Activity log for who read what.
  Enable the vault's **diagnostic setting** → *Diagnostic settings → add* →
  send *Audit* events to Log Analytics so secret reads are queryable.

## 7. Key Vault hardening (the secrets' home)

`create-all` applies the first three; the rest are one-liners:

| Control | Why | Command / setting |
|---|---|---|
| Tenant restriction | only your tenant can even *talk* to the vault | `--tenant-id <your tenant>` at create (done by `create-all`) |
| Soft delete (90 d) | a bad `delete` is recoverable; T6 answered | `--enable-soft-delete` (done) |
| Purge protection | even soft-deleted secrets can't be permanently destroyed by mistake | `--enable-purge-protection` (done) |
| RBAC-only data-plane access | disable *Key Vault Data Access Policies* once migration is complete, so access is always through Entra + roles | vault → *Properties* → enable *Managed service identity* + RBAC, then turn off the legacy data-access list |
| Network: public endpoint | GitHub runners come from the public internet, so a firewall that blocks public traffic breaks deploys; compensate with RBAC + tenant restriction + audit logs (above) | — (documented, not a fix) |
| Audit everything | every secret read lands in the Activity log | *Diagnostic settings* → Log Analytics |
| Review quarterly | `az role assignment list --scope <vault id>`; remove stale clients | — |

## 8. Fallback: the client-secret path (not recommended)

If your org cannot enable federated credentials (some restricted tenants):

1. Entra app → *Certificates & secrets → New client secret* → copy the value.
2. GitHub → repo secret `AZURE_CLIENT_SECRET` (this is now a real standing
   credential in GitHub — budget for it).
3. Workflow login step becomes:
   ```yaml
   - uses: Azure/login@v2
     with:
       client-id: ${{ secrets.AZURE_CLIENT_ID }}
       tenant-id: ${{ secrets.AZURE_TENANT_ID }}
       subscription-id: ${{ secrets.AZURE_SUBSCRIPTION_ID }}
       client-secret: ${{ secrets.AZURE_CLIENT_SECRET }}
   ```
4. **Rotate it on a schedule anyway** (e.g. every 90 days, or on every
   personnel change), because unlike the OIDC token it is long-lived and
   static.

Everything else (vault, app settings, deploy, smoke test) is identical.

## 9. Rotation runbook

| Secret | Rotate with | Downtime |
|---|---|---|
| `API_KEY` | `bash scripts/azure_bootstrap.sh rotate api` — appends to the comma-list, deploy, migrate clients, drop old, deploy | **zero** (app accepts both) |
| `CRYPTO_KEY` | `bash scripts/azure_bootstrap.sh rotate crypto` — deploy | in-flight tokens fail (`failed_count` > 0); schedule when none are pending |
| CI identity (the six IDs) | change vault/app names only if renamed; client id never changes | n/a |
| (fallback) `AZURE_CLIENT_SECRET` | Entra portal: create new, update GitHub secret, delete old | n/a — both are valid during overlap |

## 10. Pre-flight checklist

- [ ] `.env` gitignored; `git status --ignored` confirms it
- [ ] Private repo, branch protection on `main`
- [ ] Entra app `Identity Guard CI` exists, **no** client secret/certificate
- [ ] Federated credential `ig-github-actions-main` on the **CI Entra app**
      (client id), subject exactly as your runner presents it (modern:
      `repo:owner@<owner-id>/REPO@<repo-id>:ref:refs/heads/main`; legacy:
      `repo:OWNER/REPO:ref:refs/heads/main`)
- [ ] RBAC: `Key Vault Secrets User` on the vault; web-app contributor on the
      resource group — scoped, not subscription-wide
- [ ] Exactly 6 GitHub secrets, all IDs/names
- [ ] Vault: tenant-restricted, soft-delete 90 d, purge protection on
- [ ] Vault audit events flowing to Log Analytics
- [ ] Workflow pinned to action versions; no `echo` of Key Vault values
- [ ] Negative test passed: federation deleted → login fails → recreated
- [ ] Rotation runbook rehearsed once (`rotate api` against the live vault)
