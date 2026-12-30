#!/bin/sh
# Starts the OpenAI-compatible server and the Web page:
#   sh openai/start.sh --model-file models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu --mmproj-file models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu [--no-web] [--port P] [--max-tokens N] [--max-concurrency K] [--load-threads 3] [--no-async-init] [--api-key-file FILE] [--host H]
set -eu
DEMO_REPO=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
OMNI_PYTHON=${OMNI_PYTHON:-$DEMO_REPO/.venv/bin/python}
RUN_DIR=${OMNI_RUN_DIR:-$DEMO_REPO/run}
if [ ! -x "$OMNI_PYTHON" ]; then
  echo "Create the Demo environment first (see README: Install)." >&2
  exit 1
fi
cd "$DEMO_REPO"
exec "$OMNI_PYTHON" "$DEMO_REPO/openai/serve.py" --store-dir "$RUN_DIR" "$@"
