#!/usr/bin/env bash
# Démarre LiteLLM puis le serveur OpenCode du projet (ports dans .env : 4000 et 4096 par défaut).
# Interface web d'OpenCode : http://127.0.0.1:4096 (utilisateur « opencode », mot de passe de .env).
set -euo pipefail
cd "$(dirname "$0")/.."
# uv, litellm et opencode ne sont pas toujours dans le PATH (Windows : ~/.local/bin, npm global).
export PATH="$HOME/.local/bin:$HOME/AppData/Roaming/npm:/c/Program Files/nodejs:$PATH"
# Sous Windows, sans UTF-8 forcé, LiteLLM plante au démarrage (bannière non encodable en cp1252).
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8
set -a; source .env; set +a
: "${OPENCODE_API_KEY:?OPENCODE_API_KEY manquante dans .env (clé OpenCode Go, lue par litellm.yaml)}"
: "${OPENCODE_SERVER_PASSWORD:?OPENCODE_SERVER_PASSWORD manquant dans .env}"
LITELLM_PORT="${LITELLM_PORT:-4000}"; OPENCODE_PORT="${OPENCODE_PORT:-4096}"
export LITELLM_URL="http://127.0.0.1:${LITELLM_PORT}/v1"
mkdir -p .journaux
# setsid : les services survivent à la fin du shell qui les a lancés.
setsid nohup litellm --config litellm.yaml --host 127.0.0.1 --port "$LITELLM_PORT" > .journaux/litellm.log 2>&1 &
echo $! > .journaux/litellm.pid
for _ in $(seq 1 60); do curl -sf http://127.0.0.1:${LITELLM_PORT}/health/liveliness > /dev/null && break; sleep 1; done
setsid nohup opencode serve --hostname 127.0.0.1 --port "$OPENCODE_PORT" > .journaux/opencode.log 2>&1 &
echo $! > .journaux/opencode.pid
for _ in $(seq 1 60); do curl -sf -u "opencode:$OPENCODE_SERVER_PASSWORD" http://127.0.0.1:${OPENCODE_PORT}/api/mcp > /dev/null && break; sleep 1; done
echo "LiteLLM : http://127.0.0.1:${LITELLM_PORT} · OpenCode : http://127.0.0.1:${OPENCODE_PORT}"
