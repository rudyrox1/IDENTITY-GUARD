#!/usr/bin/env bash
# =============================================================================
# Identity Guard — one-shot Azure provisioning for the App Service deployment.
#
# Requires: Azure CLI (`az`) logged in (`az login`), a GitHub repo, and an
# Entra app (client id) for the CI runner — create it in the Entra admin
# center as described in AZURE_GITHUB_SECRETS.md.
#
# Subcommands
#   create-all          Resource group + App Service plan + web app + Key Vault
#                       + RBAC for the CI client.
#   seed                Put the 8 runtime secrets into Key Vault (from .env
#                       if present, otherwise generated).
#   rotate <crypto|api> Rotate a key in Key Vault (api = zero-downtime append).
#   federate            Create the GitHub Actions OIDC federated credential
#                       on the CI Entra app (IG_CI_CLIENT_ID).
#   status              Show the state of the deployment.
#   destroy             Delete everything (including Key Vault).
#
# Configuration (environment variables, all optional)
#   IG_RESOURCE_GROUP   default: ig-azure-rg
#   IG_LOCATION         default: eastus
#   IG_SKU              default: S1  (B1 = minimum, cheaper)
#   IG_WEBAPP_NAME      default: ig-identityguard (globally unique — if the
#                       name is taken, set IG_WEBAPP_NAME=ig-identityguard-XXXX)
#   IG_KV_NAME          default: ig-identityguard-kv
#   IG_CI_CLIENT_ID     Entra app (client) id used by GitHub Actions —
#                       REQUIRED for create-all / rotate / federate
#   IG_SUBJECT          exact federated subject (PREFERRED for federate) —
#                       copy it from the AADSTS700213 CI error; overrides IG_REPO
#   IG_REPO             OWNER/REPO — legacy subject form for federate
#
# See AZURE_DEPLOYMENT.md (procedure) and AZURE_GITHUB_SECRETS.md (why this
# way keeps GitHub free of any Azure secret).
# =============================================================================
set -euo pipefail

RG="${IG_RESOURCE_GROUP:-ig-azure-rg}"
LOCATION="${IG_LOCATION:-centralus}"
SKU="${IG_SKU:-B1}"
WEBAPP_NAME="${IG_WEBAPP_NAME:-ig-identityguard}"
KV_NAME="${IG_KV_NAME:-ig-identityguard-kv}"

log()  { printf '\033[1;36m==>\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }
need_az() { command -v az >/dev/null 2>&1 || die "Azure CLI ('az') not found. Install: https://learn.microsoft.com/cli/azure/"; }
need_login() { az account show >/dev/null 2>&1 || die "Not logged in to Azure. Run: az login"; }
need_client() { [[ -n "${IG_CI_CLIENT_ID:-}" ]] || die "Set IG_CI_CLIENT_ID to the Entra app (client) id used by CI."; }

TENANT_ID() { az account show --query tenantId -o tsv; }

# ---------------------------------------------------------------- create-all
cmd_create_all() {
  need_az; need_login; need_client

  log "Resource group: $RG in $LOCATION"
  az group create --name "$RG" --location "$LOCATION" >/dev/null

  log "App Service plan: $SKU (B1 is the minimum that fits one worker)"
  local plan="ig-azure-plan"
  if ! az appservice plan show -g "$RG" -n "$plan" >/dev/null 2>&1; then
    az appservice plan create -g "$RG" -n "$plan" --sku "$SKU" --is-linux >/dev/null
  fi

  log "Web app (Linux, Python 3.12): $WEBAPP_NAME"
  if az webapp show -g "$RG" -n "$WEBAPP_NAME" >/dev/null 2>&1; then
    log "  web app already exists — skipping creation"
  else
    az webapp create -g "$RG" -n "$WEBAPP_NAME" -p "$plan" \
      --runtime "PYTHON|3.12" --assign-identity >/dev/null
    # App Service runs startup.sh (pip install + spaCy model + uvicorn) on
    # every (re)start instead of its default web server. Set the site's App
    # Command Line (appCommandLine) directly — Oryx honors it with full
    # precedence and skips framework detection. The CI deploy step sets the
    # same thing, so this is defense-in-depth for a freshly created app.
    # WEBSITES_CONTAINER_START_TIME_LIMIT: give the first boot (venv create
    # + pip install + ~400 MB spaCy model) up to 15 minutes before the
    # platform kills the container ("Site startup probe failed", ~230 s).
    az webapp config appsettings set -g "$RG" -n "$WEBAPP_NAME" \
      --settings PYTHON_VERSION=3.12 WEBSITES_CONTAINER_START_TIME_LIMIT=900 >/dev/null
    local sub_id
    sub_id="$(az account show --query id -o tsv)"
    az rest --method PATCH \
      --url "subscriptions/${sub_id}/resourceGroups/${RG}/providers/Microsoft.Web/sites/${WEBAPP_NAME}" \
      --body '{"properties":{"appCommandLine":"bash /home/site/wwwroot/startup.sh"}}' >/dev/null \
      || log "  WARNING: could not set appCommandLine — the CI deploy step will set it anyway."
    # The spaCy model needs headroom; keep the site from being scaled to 0
    # in a cheap way — optional, uncomment if you want it:
    # az webapp config auto-scale set ... (see AZURE_DEPLOYMENT.md day-2 ops)
  fi

  log "Key Vault: $KV_NAME (tenant-restricted, soft-delete + purge protection)"
  if az keyvault show -g "$RG" --name "$KV_NAME" >/dev/null 2>&1; then
    log "  key vault already exists — skipping creation"
  else
    az keyvault create -g "$RG" --name "$KV_NAME" \
      --enable-soft-delete --enable-purge-protection \
      --tenant-id "$(TENANT_ID)" >/dev/null
  fi

  log "RBAC: 'Key Vault Secrets User' for CI client $IG_CI_CLIENT_ID"
  local kv_id
  kv_id="$(az keyvault show -g "$RG" --name "$KV_NAME" --query id -o tsv)"
  az role assignment create --assignee "$IG_CI_CLIENT_ID" \
    --role "Key Vault Secrets User" --scope "$kv_id" --description "Identity Guard CI reads vault secrets" \
    || log "  WARNING: 'Key Vault Secrets User' assignment failed — CI will die at the Key Vault read step. Re-run create-all or assign the role manually."

  log "RBAC: 'Contributor' for CI client $IG_CI_CLIENT_ID (deploy + app settings)"
  # Plain 'Contributor' on the resource group is used on purpose: it covers
  # everything CI needs on the web app (app settings + zip deploy) and is the
  # role reliably visible in the portal picker. 'App Service Contributor'
  # would be the narrower alternative if it is available in your portal.
  az role assignment create --assignee "$IG_CI_CLIENT_ID" \
    --role "Contributor" --scope "$RG" \
    --description "Identity Guard CI deploys code and manages app settings" \
    || log "  WARNING: 'Contributor' assignment failed — CI will die at 'Push Key Vault values' (AuthorizationFailed on Microsoft.Web/sites/config). Re-run create-all or assign the role manually."

  log "create-all complete."

  cat <<EOF

Next steps:
  1. Seed the vault:
       bash scripts/azure_bootstrap.sh seed
  2. Create the GitHub Actions federated credential:
       IG_REPO=OWNER/REPO bash scripts/azure_bootstrap.sh federate
  3. Add the GitHub repo secrets (IDs only, no credentials):
       AZURE_CLIENT_ID         = $IG_CI_CLIENT_ID
       AZURE_TENANT_ID         = $(TENANT_ID)
       AZURE_SUBSCRIPTION_ID   = $(az account show --query id -o tsv)
       AZURE_RESOURCE_GROUP    = $RG
       AZURE_WEBAPP_NAME       = $WEBAPP_NAME
       AZURE_KEYVAULT_NAME     = $KV_NAME
     GitHub stores only these 6 values. The actual keys live in Key Vault.

  4. Push the repo to GitHub (branch main) — the deploy workflow
     .github/workflows/azure-appservice-deploy.yml runs on push.
EOF
}

# ----------------------------------------------------------------------- seed
SECRET_NAMES=(CRYPTO_KEY API_KEY PII_ENTITIES PII_LANGUAGE MIN_SCORE MAX_TEXT_LENGTH LOG_LEVEL EXPOSE_DOCS)

# Key Vault secret names allow only letters, digits and HYPHENS — underscores
# are rejected server-side (BadParameter). So vault names are hyphenated
# (CRYPTO_KEY -> CRYPTO-KEY) while App Service settings keep the underscore
# names the app reads.
vault_name() { printf '%s' "${1//_/-}"; }

kv_set() { # name value
  az keyvault secret set --vault-name "$KV_NAME" --name "$(vault_name "$1")" --value "$2" >/dev/null
}

cmd_seed() {
  need_az; need_login
  local env_file=".env"
  [[ -f "$env_file" ]] || env_file=""
  log "Seeding Key Vault '$KV_NAME' with ${#SECRET_NAMES[@]} secrets"
  [[ -n "$env_file" ]] && log "  (values from local .env when present, generated otherwise)"
  for name in "${SECRET_NAMES[@]}"; do
    local value=""
    if [[ -n "$env_file" ]]; then
      value="$(grep -E "^[[:space:]]*${name}=" "$env_file" | head -n1 | cut -d= -f2- | tr -d '"' | tr -d "'" || true)"
    fi
    if [[ -z "$value" ]]; then
      case "$name" in
        CRYPTO_KEY) value="$(openssl rand -hex 32)"; log "  $name — generated (64 hex)" ;;
        API_KEY)    value="$(openssl rand -hex 32)"; log "  $name — generated (64 hex)" ;;
        PII_ENTITIES) value="PERSON,US_SSN,LOCATION,PHONE_NUMBER,EMAIL_ADDRESS,CREDIT_CARD,CRYPTO,IBAN_CODE,IP_ADDRESS,MAC_ADDRESS"; log "  $name — default" ;;
        PII_LANGUAGE) value="en"; log "  $name — default" ;;
        MIN_SCORE)    value="0.5"; log "  $name — default" ;;
        MAX_TEXT_LENGTH) value="1000000"; log "  $name — default" ;;
        LOG_LEVEL)    value="INFO"; log "  $name — default" ;;
        EXPOSE_DOCS)  value="true"; log "  $name — default" ;;
      esac
    else
      log "  $name — from .env"
    fi
    kv_set "$name" "$value"
  done
  log "seed complete — all 8 secrets are in $KV_NAME."
  log "Deploy (any push to main) will push them into App Service settings."
  cat <<EOF

NOTE: if API_KEY was generated (not copied from .env), the value is ONLY in
Key Vault. Retrieve it for your API clients with:
  az keyvault secret show --vault-name $KV_NAME --name API-KEY --query value -o tsv
EOF
}

# --------------------------------------------------------------------- rotate
cmd_rotate() {
  local what="${1:-}"
  [[ -n "$what" ]] || die "Usage: azure_bootstrap.sh rotate <crypto|api>"
  need_az; need_login; need_client
  case "$what" in
    crypto)
      local new; new="$(openssl rand -hex 32)"
      kv_set CRYPTO_KEY "$new"
      log "New CRYPTO_KEY stored in $KV_NAME."
      cat <<EOF
IMPORTANT: tokens encrypted with the OLD key can no longer be decrypted.
  - In-flight tokens (between encrypt and decrypt) will fail -> failed_count.
  - Trigger a deploy (push or 'Run workflow') to push the new key into the
    app settings, or restart the web app from the Azure portal.
EOF
      ;;
    api)
      local current new
      current="$(az keyvault secret show --vault-name "$KV_NAME" --name API-KEY --query value -o tsv)"
      new="$(openssl rand -hex 32)"
      kv_set API_KEY "${current},${new}"
      log "Zero-downtime API key rotation: new key APPENDED to the comma-list."
      cat <<EOF
  1. Trigger a deploy / restart so the app loads the 2-key list.
  2. Point your clients at the NEW key (read from Key Vault, last entry in
     the comma-list):
       az keyvault secret show --vault-name $KV_NAME --name API-KEY --query value -o tsv
  3. When all clients are on the new key, remove the old one:
       az keyvault secret set --vault-name $KV_NAME --name API-KEY --value <NEW_KEY_ONLY>
  4. Trigger a deploy / restart again.
EOF
      ;;
    *) die "Unknown key '$what' (use: crypto | api)" ;;
  esac
}

# ------------------------------------------------------------------- federate
# The trust must live on the CI Entra APP (IG_CI_CLIENT_ID): Azure/login@v2
# exchanges GitHub's OIDC token as that app (client_id), so the federated
# credential is registered on the app — NOT on a managed identity (GitHub's
# hosted runners don't have one, and `az identity federated-credential`
# can only target managed identities anyway).
# `az ad app federated-credential` is the supported command for apps; its
# --id accepts the client id directly (no object-id lookup needed).
FIC_NAME="ig-github-actions-main"

# name<TAB>subject for each federated credential on the CI app
fic_list() {
  az ad app federated-credential list --id "$IG_CI_CLIENT_ID" \
    --query "[].{name:name,subject:subject}" -o tsv 2>/dev/null || true
}

cmd_federate() {
  need_az; need_login; need_client
  # The subject must match EXACTLY what GitHub presents (AAD exact-matches;
  # on mismatch CI fails with AADSTS700213). Many repos now get GitHub's
  # default format:
  #   repo:owner@<owner-id>/REPO@<repo-id>:ref:refs/heads/main
  # (lower-case owner + numeric IDs) — the legacy "repo:OWNER/REPO:ref:..."
  # form does NOT match those repos. The AADSTS700213 error shows the exact
  # presented subject; copy it into IG_SUBJECT.
  [[ -n "${IG_SUBJECT:-}" || -n "${IG_REPO:-}" ]] || \
    die "Set IG_SUBJECT=<exact subject from the CI error> (or IG_REPO=OWNER/REPO for the legacy subject form)."
  local issuer="https://token.actions.githubusercontent.com"
  local subject="${IG_SUBJECT:-repo:$(echo "$IG_REPO" | tr '[:lower:]' '[:upper:]'):ref:refs/heads/main}"
  log "Federated credential on CI app $IG_CI_CLIENT_ID — subject: $subject"
  local existing
  existing="$(fic_list | awk -F'\t' -v n="$FIC_NAME" '$1 == n { print $2; exit }')"
  if [[ -n "$existing" ]]; then
    if [[ "$existing" == "$subject" ]]; then
      log "'$FIC_NAME' already exists with the correct subject — nothing to do."
      return 0
    fi
    die "'$FIC_NAME' exists with a DIFFERENT subject:
  registered: $existing
  needed:     $subject
FIC subjects are immutable — delete the old one first, then re-run federate.
Note: delete takes the credential's GUID, not its name:
  1) az ad app federated-credential list --id $IG_CI_CLIENT_ID \
       --query \"[?name=='$FIC_NAME'].id\" -o tsv      # copy the GUID it prints
  2) az ad app federated-credential delete --id $IG_CI_CLIENT_ID \
       --federated-credential-id <that GUID>
  3) re-run: IG_SUBJECT='$subject' bash scripts/azure_bootstrap.sh federate"
  fi
  local params
  params="$(mktemp)"
    cat > "$params" <<EOF
{"name": "$FIC_NAME",
 "issuer": "$issuer",
 "subject": "$subject",
 "description": "Identity Guard - GitHub Actions OIDC, branch main",
 "audiences": ["api://AzureADTokenExchange"]}
EOF
  if ! az ad app federated-credential create --id "$IG_CI_CLIENT_ID" \
      --parameters "$params"; then
    rm -f "$params"
    die "Could not create the federated credential. You must OWN app '$IG_CI_CLIENT_ID' in the tenant from 'az account show'. Portal fallback: App registrations -> your app -> Certificates, keys & secrets -> Federated credentials -> Add credential (scenario 'GitHub actions deploying Azure resources', Branch = main)."
  fi
  rm -f "$params"
  log "federate complete."
  cat <<EOF
GitHub can now mint tokens for branch main
(subject: $subject) as the CI Entra app ($IG_CI_CLIENT_ID) —
no client secret anywhere.
Verify:  bash scripts/azure_bootstrap.sh status
Next:    add the 6 GitHub repo secrets listed in 'create-all complete'.
EOF
}

# --------------------------------------------------------------------- status
cmd_status() {
  need_az; need_login
  log "Web apps in $RG:"
  az webapp list -g "$RG" --query "[].{name:name,state:state,plan:plan.name}" -o table 2>/dev/null || true
  log "App settings (secrets REDACTED — only non-secret keys shown):"
  if az webapp show -g "$RG" -n "$WEBAPP_NAME" >/dev/null 2>&1; then
    az webapp config appsettings list -g "$RG" -n "$WEBAPP_NAME" \
      --query "[?value!=null].name" -o table 2>/dev/null || true
  fi
  log "Key Vault $KV_NAME secrets:"
  az keyvault secret list --vault-name "$KV_NAME" --query "[].name" -o table 2>/dev/null || true
  if [[ -n "${IG_CI_CLIENT_ID:-}" ]]; then
    log "Federated credentials on CI app $IG_CI_CLIENT_ID:"
    fic_list
  else
    log "Federated credentials: set IG_CI_CLIENT_ID to list the CI app's."
  fi
}

# -------------------------------------------------------------------- destroy
cmd_destroy() {
  need_az; need_login
  log "Deleting resource group $RG (web app, plan, Key Vault) — IRREVERSIBLE"
  # Purge protection would otherwise block the vault's deletion.
  az keyvault update --vault-name "$KV_NAME" --disable-purge-protection >/dev/null 2>&1 || true
  az group delete --name "$RG" --yes --no-wait >/dev/null
  log "destroy requested (async). Check: az group show -g $RG"
}

# ----------------------------------------------------------------------- main
cmd="${1:-}"
shift || true
case "$cmd" in
  create-all) cmd_create_all "$@" ;;
  seed)       cmd_seed "$@" ;;
  rotate)     cmd_rotate "$@" ;;
  federate)   cmd_federate "$@" ;;
  status)     cmd_status "$@" ;;
  destroy)    cmd_destroy "$@" ;;
  *)
    grep -E '^#( |$)' "$0" | sed 's/^# \{0,1\}//' | sed -n '2,40p'
    exit 1
    ;;
esac
