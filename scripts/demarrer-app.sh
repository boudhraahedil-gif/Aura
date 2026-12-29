#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:$HOME/AppData/Roaming/npm:/c/Program Files/nodejs:$PATH"
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
set -a; source .env; set +a
: "${OPENCODE_API_KEY:?OPENCODE_API_KEY manquante dans .env (clé lue par litellm.yaml)}"
: "${LITELLM_KEY:?LITELLM_KEY manquante dans .env (utilisée par Hindsight)}"
LITELLM_PORT="${LITELLM_PORT:-4000}"
HINDSIGHT_PORT="${HINDSIGHT_PORT:-8888}"
AURA_WEB_PORT="${AURA_WEB_PORT:-8000}"
if [ -z "${AURA_WEB_ORIGIN:-}" ] \
  || [ "$AURA_WEB_ORIGIN" = "http://localhost:5173" ] \
  || [ "$AURA_WEB_ORIGIN" = "http://127.0.0.1:5173" ]; then
  export AURA_WEB_ORIGIN="http://127.0.0.1:${AURA_WEB_PORT}"
fi
export LITELLM_URL="http://127.0.0.1:${LITELLM_PORT}/v1"
export AURA_BIND_HOST="${AURA_BIND_HOST:-127.0.0.1}"
export AURA_AUTH_DEV_MODE="${AURA_AUTH_DEV_MODE:-true}"

if [ ! -x .venv/bin/python ]; then
  echo "Environnement Python absent : uv venv --python 3.12 .venv && uv pip install -p .venv -r requirements.txt" >&2
  exit 1
fi
if ! command -v litellm > /dev/null || ! command -v docker > /dev/null || ! command -v npm > /dev/null; then
  echo "Prérequis manquant : installez LiteLLM, Docker Compose et Node/npm." >&2
  exit 1
fi

if [ ! -x frontend/node_modules/.bin/vite ] || [ ! -d frontend/node_modules/vite-plugin-pwa ]; then
  npm --prefix frontend ci
fi
npm --prefix frontend run build

mkdir -p .journaux
litellm_pid=""
api_pid=""
started_hindsight=0

cleanup() {
  local exit_code=$?
  trap - EXIT INT TERM
  if [ -n "$api_pid" ]; then
    kill "$api_pid" 2>/dev/null || true
    wait "$api_pid" 2>/dev/null || true
  fi
  if [ "$started_hindsight" -eq 1 ]; then
    ./scripts/arreter-hindsight.sh || true
  fi
  if [ -n "$litellm_pid" ]; then
    kill "$litellm_pid" 2>/dev/null || true
    wait "$litellm_pid" 2>/dev/null || true
  fi
  exit "$exit_code"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if ! curl -sf "http://127.0.0.1:${LITELLM_PORT}/health/liveliness" > /dev/null; then
  litellm --config litellm.yaml --host 127.0.0.1 --port "$LITELLM_PORT" \
    > .journaux/litellm.log 2>&1 &
  litellm_pid=$!
  for _ in $(seq 1 60); do
    curl -sf "http://127.0.0.1:${LITELLM_PORT}/health/liveliness" > /dev/null && break
    if ! kill -0 "$litellm_pid" 2>/dev/null; then
      echo "LiteLLM s’est arrêté au démarrage. Consultez .journaux/litellm.log." >&2
      exit 1
    fi
    sleep 1
  done
fi
if ! curl -sf "http://127.0.0.1:${LITELLM_PORT}/health/liveliness" > /dev/null; then
  echo "LiteLLM n’a pas démarré. Consultez .journaux/litellm.log." >&2
  exit 1
fi

if ! curl -sf "http://127.0.0.1:${HINDSIGHT_PORT}/health" > /dev/null; then
  started_hindsight=1
  ./scripts/demarrer-hindsight.sh
fi
if ! curl -sf "http://127.0.0.1:${HINDSIGHT_PORT}/health" > /dev/null; then
  echo "Hindsight n’est pas disponible sur le port ${HINDSIGHT_PORT}." >&2
  exit 1
fi

echo "Démarrage AURA sur http://127.0.0.1:${AURA_WEB_PORT} · LiteLLM : ${LITELLM_PORT} · Hindsight : ${HINDSIGHT_PORT}"
.venv/bin/python -m uvicorn aura_web.server:app \
  --host "$AURA_BIND_HOST" --port "$AURA_WEB_PORT" &
api_pid=$!
for _ in $(seq 1 60); do
  if curl -sf "http://127.0.0.1:${AURA_WEB_PORT}/health" > /dev/null; then
    break
  fi
  if ! kill -0 "$api_pid" 2>/dev/null; then
    echo "Le serveur AURA s’est arrêté au démarrage." >&2
    exit 1
  fi
  sleep 1
done
if ! curl -sf "http://127.0.0.1:${AURA_WEB_PORT}/health" > /dev/null; then
  echo "Le serveur AURA n’a pas répondu sur le port ${AURA_WEB_PORT}." >&2
  exit 1
fi
echo "AURA opérationnelle : http://127.0.0.1:${AURA_WEB_PORT}"
wait "$api_pid"
