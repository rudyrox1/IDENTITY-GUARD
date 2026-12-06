"""Azure deployment deck — slides 1-10 (see azure_presentation.txt for notes)."""
from deck_lib import (Inches, Pt, NAVY, NAVY2, TEAL, CYAN, INK, MUTED, WHITE, AMBER,
                      GREEN, RED, REDDT, LIGHT, CODEBG, CODE, BODY, add_slide, box, R, add_text,
                      add_arrow, header, footer, chip, code_panel,
                      PP_ALIGN, MSO_ANCHOR, MSO_SHAPE)

W = WHITE
def _node(s, x, y, w, h, title, caption, fill, tcolor, cc=None):
    box(s, x, y, w, h, fill=fill, radius=0.12)
    add_text(s, x + Inches(0.12), y + Inches(0.1), w - Inches(0.24), h - Inches(0.2), [
        {"runs": [R(title, 13, True, c=tcolor)], "align": PP_ALIGN.CENTER},
        {"runs": [R(caption, 9.5, c=cc or MUTED)], "align": PP_ALIGN.CENTER, "sb": 2},
    ], anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- slide 1
def slide1(prs):
    s = add_slide(prs, dark=True)
    add_text(s, Inches(0.9), Inches(1.05), Inches(11.5), Inches(0.4),
             [{"runs": [R("AZURE APP SERVICE DEPLOYMENT — NO DOCKER", 13, True, c=CYAN)]}])
    add_text(s, Inches(0.9), Inches(1.55), Inches(11.5), Inches(1.3),
             [{"runs": [R("Identity Guard on Azure", 50, True, c=WHITE)]}])
    add_text(s, Inches(0.9), Inches(2.9), Inches(11.2), Inches(1.4), [
        {"runs": [R("The same service, hosted on Azure Web App Service (Linux, Python 3.12). ", 16, c=W()),
                  R("GitHub Actions deploys the code from the repo; Azure Key Vault holds every secret that lives in .env locally. The app itself is unchanged — it just reads environment variables.", 16, c=W())], "line": 1.25},
    ])
    x = Inches(0.9)
    for t in ["Azure App Service", "Key Vault", "GitHub Actions", "OIDC (no client secret)"]:
        c = chip(s, x, Inches(4.55), t, fill=NAVY2)
        x = c.left + c.width + Inches(0.22)
    add_text(s, Inches(0.9), Inches(5.4), Inches(11), Inches(0.4),
             [{"runs": [R("https://ig-identityguard.azurewebsites.net", 14, True, c=CYAN, f=CODE)]}])
    box(s, Inches(0.9), Inches(6.6), Inches(2.2), Pt(3), fill=TEAL, shape=MSO_SHAPE.RECTANGLE)

def W():
    return WHITE

# ---------------------------------------------------------------- slide 2
def slide2(prs):
    s = add_slide(prs)
    header(s, "Local vs. cloud", "Same app — two ways to run it", 2)
    box(s, Inches(0.6), Inches(1.7), Inches(6.0), Inches(4.9), fill=WHITE, line=MUTED, radius=0.06)
    add_text(s, Inches(0.9), Inches(1.95), Inches(5.4), Inches(4.5), [
        {"runs": [R("STAYS THE SAME", 12, True, c=TEAL)]},
        {"runs": [R("•  FastAPI service, Presidio detection, AES-256-GCM tokens", 11.5, c=INK)], "sb": 8, "line": 1.3},
        {"runs": [R("•  POST /v1/encrypt · POST /v1/decrypt · X-API-Key auth", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("•  app/config.py reads CRYPTO_KEY, API_KEY, … from the environment", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("•  Same CRYPTO_KEY ⇒ tokens made locally still decrypt in the cloud", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("•  Zero changes to application code", 12, True, c=GREEN)], "sb": 10, "line": 1.3},
    ])
    box(s, Inches(6.73), Inches(1.7), Inches(5.99), Inches(4.9), fill=NAVY, radius=0.06)
    add_text(s, Inches(7.03), Inches(1.95), Inches(5.4), Inches(4.5), [
        {"runs": [R("CHANGES (the platform, not the app)", 12, True, c=CYAN)]},
        {"runs": [R("•  Docker image → App Service Linux, Python 3.12", 11.5, c=W())], "sb": 8, "line": 1.3},
        {"runs": [R("•  docker compose up → git push to main", 11.5, c=W())], "sb": 4, "line": 1.3},
        {"runs": [R("•  .env file on the host → Azure Key Vault secrets", 11.5, c=W())], "sb": 4, "line": 1.3},
        {"runs": [R("•  compose healthcheck → CI smoke test (health + round trip)", 11.5, c=W())], "sb": 4, "line": 1.3},
        {"runs": [R("•  startup.sh: pip install → spaCy model (cached) → uvicorn", 11.5, c=W())], "sb": 4, "line": 1.3},
    ])

# ---------------------------------------------------------------- slide 3
def slide3(prs):
    s = add_slide(prs)
    header(s, "Architecture", "One push to main = one verified deploy", 3)
    _node(s, Inches(0.6), Inches(2.1), Inches(2.3), Inches(1.5), "GitHub repo", "code + workflow (main)", WHITE, NAVY)
    _node(s, Inches(3.85), Inches(2.1), Inches(2.7), Inches(1.5), "GitHub Actions", "OIDC login — no client secret", TEAL, WHITE, WHITE)
    _node(s, Inches(7.4), Inches(2.1), Inches(2.5), Inches(1.5), "Azure Key Vault", "CRYPTO_KEY, API_KEY, … (8 secrets)", NAVY, WHITE, WHITE)
    _node(s, Inches(10.75), Inches(2.1), Inches(1.98), Inches(1.5), "App Service", "app settings (env vars)", LIGHT, NAVY)
    for x1, x2 in [(2.95, 3.78), (6.6, 7.33), (9.95, 10.68)]:
        add_arrow(s, Inches(x1), Inches(2.85), Inches(x2), Inches(2.85), color=TEAL)
    # secrets path (dashed feel: second row of arrows)
    _node(s, Inches(7.4), Inches(4.35), Inches(2.5), Inches(1.3), "Deploy: zip package", "startup.sh runs at boot (cached)", WHITE, NAVY)
    _node(s, Inches(10.75), Inches(4.35), Inches(1.98), Inches(1.3), "Live service", "…azurewebsites.net", TEAL, WHITE, WHITE)
    add_arrow(s, Inches(11.7), Inches(3.65), Inches(11.7), Inches(4.3), color=TEAL)
    box(s, Inches(0.6), Inches(6.05), Inches(12.13), Inches(0.85), fill=LIGHT, radius=0.14)
    add_text(s, Inches(0.95), Inches(6.05), Inches(11.5), Inches(0.85), [
        {"runs": [R("Secrets flow:  ", 13, True, c=TEAL),
                  R("Key Vault → Actions (deploy time) → App Service app settings → env vars → app.  The app never reads a .env file in the cloud.", 13, c=INK)], "line": 1.15},
    ], anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- slide 4
def slide4(prs):
    s = add_slide(prs)
    header(s, "Secrets model", "Keys in Key Vault — only IDs in GitHub", 4)
    code_panel(s, Inches(0.6), Inches(1.7), Inches(6.0), Inches(4.35),
        "IN AZURE KEY VULT  (8 secrets, names = env var names)",
        [("CRYPTO_KEY        AES-256 key material (64 hex)", None, False),
         ("API_KEY           client auth (comma-list = rotation)", None, False),
         ("PII_ENTITIES      which of the 10 types to mask", None, False),
         ("PII_LANGUAGE      en", None, False),
         ("MIN_SCORE         recognizer confidence cutoff", None, False),
         ("MAX_TEXT_LENGTH   request size guard", None, False),
         ("LOG_LEVEL         INFO", None, False),
         ("EXPOSE_DOCS       Swagger on/off", None, False),
         ("", None, False),
         ("never: GitHub, the repo, logs, or docs", AMBER, True)])
    code_panel(s, Inches(6.73), Inches(1.7), Inches(5.99), Inches(4.35),
        "IN GITHUB REPO SECRETS  (6 values — identifiers, NOT credentials)",
        [("AZURE_CLIENT_ID         Entra app id for CI", None, False),
         ("AZURE_TENANT_ID         AAD tenant", None, False),
         ("AZURE_SUBSCRIPTION_ID   Azure subscription", None, False),
         ("AZURE_RESOURCE_GROUP    ig-azure-rg", None, False),
         ("AZURE_WEBAPP_NAME       ig-identityguard", None, False),
         ("AZURE_KEYVAULT_NAME     ig-identityguard-kv", None, False),
         ("", None, False),
         ("with no key, these six cannot sign in to Azure", AMBER, True),
         ("no AZURE_CLIENT_SECRET exists — that is the point", GREEN, True)])
    box(s, Inches(0.6), Inches(6.25), Inches(12.13), Inches(0.75), fill=NAVY, radius=0.14)
    add_text(s, Inches(0.95), Inches(6.25), Inches(11.5), Inches(0.75), [
        {"runs": [R("Why it's safe:  ", 13, True, c=CYAN),
                  R("leaking GitHub costs nothing; the actual keys only ever exist in Key Vault and the running app's environment.", 13, c=WHITE)], "line": 1.15},
    ], anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- slide 5
def slide5(prs):
    s = add_slide(prs)
    header(s, "Store securely in GitHub", "OIDC federation — nothing secret to steal", 5)
    code_panel(s, Inches(0.6), Inches(1.7), Inches(6.35), Inches(3.4),
        "THE TRUST STATEMENT (lives on the web app's managed identity)",
        [("az identity federated-credential create", None, False),
         ("  --name ig-github-actions-main", None, False),
         ("  --identity ig-identityguard", None, False),
         ("  --issuer https://token.actions.githubusercontent.com", None, False),
         ("  --subject repo:OWNER/REPO:ref:refs/heads/main", None, False),
         ("", None, False),
         ("token lifetime: ~1 hour, per job, RBAC-scoped", CYAN, True)])
    box(s, Inches(7.15), Inches(1.7), Inches(5.57), Inches(3.4), fill=WHITE, line=MUTED, radius=0.07)
    add_text(s, Inches(7.45), Inches(1.95), Inches(5.0), Inches(3.0), [
        {"runs": [R("WHY THIS BEATS A CLIENT SECRET", 11.5, True, c=TEAL)]},
        {"runs": [R("•  GitHub holds zero standing credentials", 11.5, c=INK)], "sb": 8, "line": 1.35},
        {"runs": [R("•  Trust is repo- and branch-scoped — a fork cannot mint tokens", 11.5, c=INK)], "sb": 4, "line": 1.35},
        {"runs": [R("•  Revoke = delete the credential. Instant.", 11.5, c=INK)], "sb": 4, "line": 1.35},
        {"runs": [R("•  Least privilege: Secrets User on one vault, web-app contributor on one app", 11.5, c=INK)], "sb": 4, "line": 1.35},
        {"runs": [R("•  Nothing to rotate on the GitHub side", 11.5, c=INK)], "sb": 4, "line": 1.35},
    ])
    box(s, Inches(0.6), Inches(5.4), Inches(12.13), Inches(1.0), fill=REDDT, line=RED, radius=0.1)
    add_text(s, Inches(0.95), Inches(5.4), Inches(11.5), Inches(1.0), [
        {"runs": [R("Rule:  ", 13.5, True, c=RED),
                  R("if a setup guide asks you for an Azure client secret, you are on the old path. The only fallback is a documented 90-day-rotation compromise (AZURE_GITHUB_SECRETS.md §8).", 13, c=INK)], "line": 1.2},
    ], anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- slide 6
def slide6(prs):
    s = add_slide(prs)
    header(s, "One script", "scripts/azure_bootstrap.sh — the whole lifecycle", 6)
    code_panel(s, Inches(0.6), Inches(1.7), Inches(6.35), Inches(4.55),
        "SIX SUBCOMMANDS",
        [("create-all", CYAN, True),
         ("  RG + plan + web app + Key Vault + RBAC", None, False),
         ("", None, False),
         ("seed", CYAN, True),
         ("  the 8 secrets into Key Vault", None, False),
         ("  (.env values if present, else generated)", None, False),
         ("", None, False),
         ("federate", CYAN, True),
         ("  IG_REPO=OWNER/REPO  →  OIDC trust for main", None, False),
         ("", None, False),
         ("rotate api   |   rotate crypto", CYAN, True),
         ("  zero-downtime append  |  key swap", None, False),
         ("", None, False),
         ("status   |   destroy", CYAN, True),
         ("  (status never prints secret values)", None, False),
         ("", None, False),
         ("safe to re-run — existing resources are skipped", GREEN, True)])
    box(s, Inches(7.15), Inches(1.7), Inches(5.57), Inches(4.55), fill=WHITE, line=MUTED, radius=0.07)
    add_text(s, Inches(7.45), Inches(1.95), Inches(5.0), Inches(4.1), [
        {"runs": [R("DETERMINISTIC NAMES", 11.5, True, c=TEAL)]},
        {"runs": [R("•  ig-azure-rg · ig-identityguard · ig-identityguard-kv", 11.5, c=INK)], "sb": 8, "line": 1.3},
        {"runs": [R("•  web app name is globally unique — if taken:", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("    IG_WEBAPP_NAME=ig-identityguard-XXXX", 10.5, c=TEAL, f=CODE)], "sb": 2, "line": 1.2},
        {"runs": [R("•  overrides: IG_LOCATION, IG_SKU (B1/S1), IG_KV_NAME", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("•  one login (az login) covers every subcommand", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("•  the script prints the 6 GitHub secrets to add — and nothing sensitive", 11.5, c=INK)], "sb": 8, "line": 1.3},
        {"runs": [R("Provisioning = one command, not ten portal clicks.", 12, True, c=GREEN)], "sb": 10, "line": 1.3},
    ])

# ---------------------------------------------------------------- slide 7
def slide7(prs):
    s = add_slide(prs)
    header(s, "CI pipeline", ".github/workflows/azure-appservice-deploy.yml", 7)
    code_panel(s, Inches(0.6), Inches(1.7), Inches(6.35), Inches(4.55),
        "FIVE STEPS, IN ORDER",
        [("1  Azure/login@v2", CYAN, True),
         ("      OIDC — client-id + tenant + subscription, no secret", None, False),
         ("2  Azure/KeyVault@v2", CYAN, True),
         ("      reads the 8 secrets into the job env", None, False),
         ("3  appservice-deploy-app-settings-action@v1", CYAN, True),
         ("      pushes them as App Service settings (env vars)", None, False),
         ("4  Azure/webapps@v2", CYAN, True),
         ("      zip-deploy — pack: true, deployZipPackage: true", None, False),
         ("5  Smoke test (bash + curl)", CYAN, True),
         ("      /health poll ≤ 12 min → encrypt → decrypt round trip", None, False),
         ("", None, False),
         ("actions pinned: checkout@v4 · login@v2 · KeyVault@v2", GREEN, True),
         ("triggers: push to main + manual 'Run workflow'", GREEN, True)])
    box(s, Inches(7.15), Inches(1.7), Inches(5.57), Inches(4.55), fill=WHITE, line=MUTED, radius=0.07)
    add_text(s, Inches(7.45), Inches(1.95), Inches(5.0), Inches(4.1), [
        {"runs": [R("WHY THAT ORDER", 11.5, True, c=TEAL)]},
        {"runs": [R("•  settings BEFORE code: the restart triggered by the deploy already sees current secrets", 11.5, c=INK)], "sb": 8, "line": 1.3},
        {"runs": [R("•  no .env ever touches the runner — values go job env → app settings, never a file", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("•  the 8 Key Vault values are NOT log-masked by GitHub — the workflow never echoes them", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("THE SMOKE TEST IS THE VERIFICATION", 11.5, True, c=TEAL)], "sb": 10},
        {"runs": [R("•  asserts -pii tokens in encrypt, exact round trip, failed_count == 0", 11.5, c=INK)], "sb": 6, "line": 1.3},
        {"runs": [R("•  a green run = the service is live and correct end-to-end", 12, True, c=GREEN)], "sb": 6, "line": 1.3},
    ])

# ---------------------------------------------------------------- slide 8
def slide8(prs):
    s = add_slide(prs)
    header(s, "Runtime", "startup.sh — what App Service runs on every boot", 8)
    code_panel(s, Inches(0.6), Inches(1.7), Inches(6.35), Inches(4.55),
        "THREE PHASES (set -euo pipefail)",
        [("1  pip install --no-cache-dir -r requirements.txt", CYAN, True),
         ("      FastAPI, Presidio, spaCy, cryptography", None, False),
         ("", None, False),
         ("2  spaCy model — only if missing", CYAN, True),
         ("      python -m spacy download en_core_web_lg   (~560 MB)", None, False),
         ("      cached on the site filesystem → fast restarts", None, False),
         ("", None, False),
         ("3  exec uvicorn app.main:app", CYAN, True),
         ("      --host 0.0.0.0 --port ${PORT:-8000}", None, False),
         ("      --workers 1   --proxy-headers", None, False),
         ("", None, False),
         ("PORT comes from App Service — zero hard-coding", GREEN, True)])
    box(s, Inches(7.15), Inches(1.7), Inches(5.57), Inches(4.55), fill=WHITE, line=MUTED, radius=0.07)
    add_text(s, Inches(7.45), Inches(1.95), Inches(5.0), Inches(4.1), [
        {"runs": [R("WHY THIS WORKS ON A MANAGED PLAN", 11.5, True, c=TEAL)]},
        {"runs": [R("•  WEBSITE_STARTUP_FILE=startup.sh replaces the default web server", 11.5, c=INK)], "sb": 8, "line": 1.3},
        {"runs": [R("•  idempotent: every phase checks before doing — reboots are cheap", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("•  first boot is slow (model download) — CI polls /health up to 12 min", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("•  workers=1 is deliberate: the model lives in-process", 11.5, c=INK)], "sb": 4, "line": 1.3},
        {"runs": [R("•  need more throughput? scale OUT (more instances), not workers", 12, True, c=GREEN)], "sb": 8, "line": 1.3},
        {"runs": [R("•  the app code itself is untouched by any of this", 11.5, c=INK)], "sb": 4, "line": 1.3},
    ])

# ---------------------------------------------------------------- slide 9
def slide9(prs):
    s = add_slide(prs)
    header(s, "Day-2 operations", "Rotate, harden, scale — all scripted", 9)
    def card(x, y, w, h, title, accent, lines):
        box(s, x, y, w, h, fill=WHITE, line=MUTED, radius=0.07)
        box(s, x, y, Inches(0.09), h, fill=accent, shape=MSO_SHAPE.RECTANGLE)
        paras = [{"runs": [R(title, 12.5, True, c=accent)]}]
        for ln in lines:
            paras.append({"runs": [R(ln, 11, c=INK)], "sb": 5, "line": 1.3})
        add_text(s, x + Inches(0.3), y + Inches(0.18), w - Inches(0.5), h - Inches(0.36), paras)
    card(Inches(0.6), Inches(1.7), Inches(4.0), Inches(2.35),
         "Rotate API_KEY — zero downtime", TEAL,
         ["•  append new key to the comma-list, deploy, switch clients, drop old",
          "•  rotate api does the vault half for you"])
    card(Inches(4.8), Inches(1.7), Inches(4.0), Inches(2.35),
         "Rotate CRYPTO_KEY — plan the window", AMBER,
         ["•  rotate crypto, then deploy/restart",
          "•  old-key tokens can no longer decrypt (failed_count > 0)",
          "•  only when no in-flight tokens matter"])
    card(Inches(9.0), Inches(1.7), Inches(3.73), Inches(2.35),
         "Harden", NAVY,
         ["•  EXPOSE_DOCS=false in production",
          "•  private repo + branch protection on main",
          "•  vault audit events → Log Analytics"])
    card(Inches(0.6), Inches(4.3), Inches(4.0), Inches(2.25),
         "Scale", NAVY,
         ["•  workers=1; the model is per-process",
          "•  more instances (auto-scale) or app + Front Door",
          "•  B1 minimum · S1 recommended (~1 GB RAM)"])
    card(Inches(4.8), Inches(4.3), Inches(4.0), Inches(2.25),
         "Observe", NAVY,
         ["•  logs: JSON to stdout, PII bodies never logged",
          "•  portal Console shows the startup.sh phases",
          "•  /health is your liveness + readiness signal"])
    card(Inches(9.0), Inches(4.3), Inches(3.73), Inches(2.25),
         "Teardown", RED,
         ["•  destroy — deletes the resource group",
          "•  disables purge protection first (vault)",
          "•  IRREVERSIBLE — rehearse the names, not the command"])

# ---------------------------------------------------------------- slide 10
def slide10(prs):
    s = add_slide(prs, dark=True)
    header(s, "Summary", "What you ship, and the rule that holds it together", 10, dark=True)
    _node(s, Inches(0.6), Inches(1.75), Inches(2.55), Inches(1.5), "Key Vault", "8 secrets — the only home of real keys", NAVY2, WHITE, WHITE)
    _node(s, Inches(3.5), Inches(1.75), Inches(2.55), Inches(1.5), "GitHub repo", "6 IDs/names + the workflow — zero credentials", NAVY2, WHITE, WHITE)
    _node(s, Inches(6.4), Inches(1.75), Inches(2.55), Inches(1.5), "GitHub Actions", "OIDC login, ~1-hour token, RBAC-scoped", TEAL, WHITE, WHITE)
    _node(s, Inches(9.3), Inches(1.75), Inches(3.43), Inches(1.5), "App Service", "env vars at runtime · same app code · https", NAVY2, WHITE, WHITE)
    box(s, Inches(0.6), Inches(3.75), Inches(12.13), Inches(1.35), fill=NAVY2, radius=0.1)
    add_text(s, Inches(0.95), Inches(3.75), Inches(11.5), Inches(1.35), [
        {"runs": [R("The rule:  ", 14, True, c=CYAN),
                  R("secrets live in Key Vault. GitHub stores only IDs and names and signs in with a time-limited OIDC token. Leaking GitHub costs nothing — the keys never were there.", 13.5, c=WHITE)], "line": 1.25},
    ], anchor=MSO_ANCHOR.MIDDLE)
    box(s, Inches(0.6), Inches(5.35), Inches(12.13), Inches(1.45), fill=NAVY2, radius=0.1)
    add_text(s, Inches(0.95), Inches(5.45), Inches(11.5), Inches(1.25), [
        {"runs": [R("Pre-flight (full list in AZURE_GITHUB_SECRETS.md §10):", 11, True, c=CYAN)]},
        {"runs": [R(".env gitignored   ·   Entra app with NO client secret   ·   federated credential on main   ·   RBAC scoped to one vault + one app   ·   vault tenant-restricted + soft-delete + purge protection   ·   negative test: delete federation → login fails", 10.5, c=WHITE)], "sb": 6, "line": 1.35},
    ])
    add_text(s, Inches(0.9), Inches(7.0), Inches(11.5), Inches(0.4),
             [{"runs": [R("A green CI run IS the verification — health, round trip, and zero failed tokens on the live URL.", 12.5, True, c=CYAN)]}])

# ----------------------------------------------------------------------- build
def build(prs):
    slide1(prs)
    slide2(prs)
    slide3(prs)
    slide4(prs)
    slide5(prs)
    slide6(prs)
    slide7(prs)
    slide8(prs)
    slide9(prs)
    slide10(prs)
