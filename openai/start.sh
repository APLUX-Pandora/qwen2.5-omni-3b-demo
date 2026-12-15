#!/bin/sh
# Starts the OpenAI-compatible server and the Web page: sh openai/start.sh [--no-web] [--port P] [--max-tokens N] [--max-concurrency K] [--no-async-init] [--api-key-file FILE] [--host H]
set -eu
DEMO_REPO=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
OMNI_PYTHON=${OMNI_PYTHON:-$DEMO_REPO/.venv/bin/python}
MODEL_DIR=${OMNI_MODEL_DIR:-$DEMO_REPO/models}
RUN_DIR=${OMNI_RUN_DIR:-$DEMO_REPO/run}
if [ ! -x "$OMNI_PYTHON" ]; then
  echo "Create the Demo environment first (see README: Install)." >&2
  exit 1
fi
cd "$DEMO_REPO"
exec "$OMNI_PYTHON" "$DEMO_REPO/openai/serve.py" --models "$MODEL_DIR" --store-dir "$RUN_DIR" "$@"
