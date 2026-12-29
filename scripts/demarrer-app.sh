#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:$HOME/AppData/Roaming/npm:/c/Program Files/nodejs:$PATH"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
set -a; source .env; set +a
: "${OPENCODE_API_KEY:?OPENCODE_API_KEY manquante dans .env (clé lue par litellm.yaml)}"
LITELLM_PORT="${LITELLM_PORT:-4000}"
export LITELLM_URL="http://127.0.0.1:${LITELLM_PORT}/v1"
export AURA_BIND_HOST="${AURA_BIND_HOST:-127.0.0.1}"
export AURA_AUTH_DEV_MODE="${AURA_AUTH_DEV_MODE:-true}"

mkdir -p .journaux
if ! curl -sf "http://127.0.0.1:${LITELLM_PORT}/health/liveliness" > /dev/null; then
  setsid nohup litellm --config litellm.yaml --host 127.0.0.1 --port "$LITELLM_PORT" \
    > .journaux/litellm.log 2>&1 &
  echo $! > .journaux/litellm.pid
  for _ in $(seq 1 60); do
    curl -sf "http://127.0.0.1:${LITELLM_PORT}/health/liveliness" > /dev/null && break
    sleep 1
  done
fi
if ! curl -sf "http://127.0.0.1:${LITELLM_PORT}/health/liveliness" > /dev/null; then
  echo "LiteLLM n’a pas démarré. Consultez .journaux/litellm.log." >&2
  exit 1
fi

echo "AURA : http://localhost:5173 · API : http://${AURA_BIND_HOST}:${AURA_WEB_PORT:-8000}"
exec .venv/bin/python -m uvicorn aura_web.server:app \
  --host "$AURA_BIND_HOST" --port "${AURA_WEB_PORT:-8000}"
