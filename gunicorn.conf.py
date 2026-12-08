"""Gunicorn config for Identity Guard on Azure App Service (no Docker).

Gunicorn loads this file because the ``PYTHON_USE_GUNICORN_CONFIG_FROM_PATH``
app setting points at it (Oryx passes it as ``-c`` inside ``GUNICORN_CMD_ARGS``);
gunicorn also auto-discovers a ``gunicorn.conf.py`` in the working directory
(gunicorn's cwd is the app root), so this works either way.

Precedence (gunicorn ``load_config``): this file is applied first, then
``GUNICORN_CMD_ARGS`` env settings, then real CLI flags. Oryx supplies
``--timeout 600 --bind=0.0.0.0:<port> --chdir=<appDir>`` via the env, so this
file deliberately only sets the two things Oryx's command does not:
``worker_class`` (ASGI/uvicorn) and ``workers`` (keep one — the spaCy model
lives in-process, N workers = N copies in RAM).
"""

# ASGI (FastAPI) support: run the app through uvicorn's gunicorn worker.
worker_class = "uvicorn.workers.UvicornWorker"

# Deliberate single worker: the spaCy model (en_core_web_lg, ~560 MB) is
# loaded per process; B1 App Service has 1.75 GB RAM and the model is shared
# state, so extra workers only cost memory without adding throughput benefit.
workers = 1
