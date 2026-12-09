#!/usr/bin/env bash
# =============================================================================
# Identity Guard — startup script for Azure App Service (Linux, Python)
#
# App Service runs this script on EVERY (re)start instead of its default web
# server (it is the site's App Command Line). It must be idempotent: safe to
# re-run, with the heavy steps cached after the first boot.
#
# Persistence matters: on App Service Linux only /home survives a container
# restart. So everything the app needs (pip dependencies + the spaCy model)
# is installed into a virtualenv UNDER /home — Oryx's conventional location
# /home/site/wwwroot/antenv — NOT into the image's system python (wiped on
# every restart, which is why a plain "pip install" here re-downloads per
# boot). A plain restart then takes seconds; only a brand-new container
# re-runs the installs once.
#
#   1) python -m venv antenv            (once per container)
#   2) pip install -r requirements.txt  (no-op when satisfied)
#   3) spacy download en_core_web_lg    (once per container, ~400 MB wheel)
#   4) exec uvicorn app.main:app        (binds to $PORT, set by App Service)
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

# Persistent venv, in Oryx's conventional spot. It lives under /home, so it
# (and everything pip installs into it, including the spaCy model) survives
# container restarts. The system python outside /home does not persist.
VENV_DIR="$(pwd)/antenv"
if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  echo "==> creating persistent venv at $VENV_DIR (first boot)..."
  python -m venv "$VENV_DIR"
fi
PY="$VENV_DIR/bin/python"

echo "==> Identity Guard boot"
echo "==> $("$PY" --version 2>&1) on $(uname -srm)"

# 1) Python dependencies ------------------------------------------------------
# --no-cache-dir keeps the site filesystem small; on later boots this only
# re-verifies the pins, it does not re-download anything.
"$PY" -m pip install --disable-pip-version-check --no-cache-dir -r requirements.txt

# 2) spaCy NLP model required by Presidio's default AnalyzerEngine -----------
# First boot on a container downloads the ~400 MB wheel (several minutes).
# It lands in the venv under /home, so it persists across restarts —
# downloaded once per container, not once per boot.
# find_spec only checks the model PACKAGE exists — spacy.load() would load
# the whole model into RAM just to test presence (OOM risk on a small plan).
if ! "$PY" -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('en_core_web_lg') else 1)" >/dev/null 2>&1; then
  echo "==> downloading spaCy model en_core_web_lg (~400 MB, first boot)..."
  "$PY" -m spacy download en_core_web_lg
else
  echo "==> spaCy model en_core_web_lg already installed (persistent venv)"
fi

# 3) Serve --------------------------------------------------------------------
# Fail fast and LOUDLY if the app cannot even construct (missing CRYPTO_KEY /
# API_KEY app settings, import errors). Otherwise App Service would just
# serve its welcome page and we would never see the reason.
echo "==> sanity check: import app.main (validates app settings + imports)"
"$PY" -c "import app.main"

# App Service sets PORT (default 8000) and routes front-door traffic to it.
# workers=1: the spaCy model lives in-process; more workers = N model copies
# in RAM. Scale out with a second App Service instance + traffic manager, or
# accept the RAM cost of workers=2 on a larger plan. See AZURE_DEPLOYMENT.md.
PORT="${PORT:-8000}"
echo "==> starting uvicorn on port ${PORT} (workers=1)"
exec "$PY" -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT}" --workers 1 --proxy-headers
