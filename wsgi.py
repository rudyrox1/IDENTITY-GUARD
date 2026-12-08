"""Gunicorn entry point for Identity Guard on Azure App Service (no Docker).

Oryx's default Python framework detection (the "Flask" path) finds this file
in the app root and serves ``wsgi:app`` under gunicorn. ``gunicorn.conf.py``
(loaded via the ``PYTHON_USE_GUNICORN_CONFIG_FROM_PATH`` app setting, which
Oryx passes as ``-c``) makes the workers ASGI (uvicorn), so the FastAPI app
runs.

Local development does not use this file — run ``uvicorn app.main:app``
instead (see README / AZURE_QUICKSTART.md).
"""
import os
import sys

# Make the app package importable regardless of how the process was started.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _ensure_spacy_model():
    """Ensure Presidio's default spaCy model is present, downloading once if not.

    Presidio's default NLP engine is ``SpacyNlpEngine`` with ``en_core_web_lg``;
    it auto-downloads the model on first analyze if missing. Doing it here, in
    the gunicorn worker's import path, before the app is imported, keeps the
    download on one well-defined code path with a clear log line in the App
    Service log stream. The download is cached on the site disk
    (``site-packages`` or ``./en_core_web_lg``), so it only happens on the
    first cold start after a new image.
    """
    model = "en_core_web_lg"
    import spacy.util

    if spacy.util.is_package(model) or os.path.exists(model):
        print(f"==> spaCy model {model} already available", flush=True)
        return

    print(f"==> downloading spaCy model {model} (one-time, ~560 MB)...", flush=True)
    from spacy.cli import download

    download(model, force_download=False)
    print("==> spaCy model ready", flush=True)


_ensure_spacy_model()

from app.main import app  # noqa: E402  (app.main reads CRYPTO_KEY/API_KEY env vars at import)

__all__ = ["app"]
