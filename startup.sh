#!/usr/bin/env bash
# =============================================================================
# Identity Guard — startup script for Azure App Service (Linux, Python)
#
# App Service runs this script on EVERY (re)start instead of its default web
# server. It must be idempotent: safe to re-run, with the heavy steps cached
# after the first boot.
#
#   1) pip install -r requirements.txt     (no-op when already satisfied)
#   2) spacy download en_core_web_lg       (once, ~560 MB, cached on the site FS)
#   3) exec uvicorn app.main:app           (binds to $PORT, set by App Service)
#
# Secrets are NOT read here. CRYPTO_KEY / API_KEY / ... arrive as environment
# variables: Key Vault -> (GitHub Actions) -> App Service app settings -> env.
# See AZURE_DEPLOYMENT.md.
# =============================================================================
set -euo pipefail

# App Service swallows startup errors and falls back to the welcome page —
# keep a file copy of this boot log (the same output still goes to stdout,
# i.e. the portal Log stream).
exec > >(tee -a /tmp/ig-boot.log) 2>&1

cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUNBUFFERED=1

echo "==> Identity Guard boot"
echo "==> $(python --version 2>&1) on $(uname -srm)"

# 1) Python dependencies ------------------------------------------------------
# --no-cache-dir keeps the site filesystem small; on later boots this only
# re-verifies the pins, it does not re-download anything.
python -m pip install --disable-pip-version-check --no-cache-dir -r requirements.txt

# 2) spaCy NLP model required by Presidio's default AnalyzerEngine -----------
# First boot downloads ~560 MB (several minutes). The site filesystem persists
# across restarts, so this runs once per site lifetime (unless the slot is
# replaced).
# find_spec only checks the model PACKAGE exists — spacy.load() would load
# the whole model into RAM just to test presence (OOM risk on a B1).
if ! python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('en_core_web_lg') else 1)" >/dev/null 2>&1; then
  echo "==> spaCy model missing — downloading en_core_web_lg (first boot)..."
  python -m spacy download en_core_web_lg
else
  echo "==> spaCy model en_core_web_lg already installed (cached)"
fi

# 3) Serve --------------------------------------------------------------------
# Fail fast and LOUDLY if the app cannot even construct (missing CRYPTO_KEY /
# API_KEY app settings, import errors). Otherwise App Service would just
# serve its welcome page and we would never see the reason.
echo "==> sanity check: import app.main (validates app settings + imports)"
python -c "import app.main"

# App Service sets PORT (default 8000) and routes front-door traffic to it.
# workers=1: the spaCy model lives in-process; more workers = N model copies
# in RAM. Scale out with a second App Service instance + traffic manager, or
# accept the RAM cost of workers=2 on a P1/P2 plan. See AZURE_DEPLOYMENT.md.
PORT="${PORT:-8000}"
echo "==> starting uvicorn on port ${PORT} (workers=1)"
exec python -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT}" --workers 1 --proxy-headers
