#!/usr/bin/env bash
# Démarre PostgreSQL+pgvector (Docker) puis Hindsight 1.2.1 sur 127.0.0.1:8888.
# Hindsight garde une banque de mémoire par client ; les embeddings sont locaux
# (BAAI/bge-small-en-v1.5) et les appels LLM passent par LiteLLM (alias « principal »).
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:$PATH"

mkdir -p .secrets .journaux
if [ ! -f .secrets/hindsight.env ]; then
  printf 'HINDSIGHT_DB_PASSWORD=%s\n' "$(openssl rand -hex 24)" > .secrets/hindsight.env
  chmod 600 .secrets/hindsight.env
fi
set -a; source .secrets/hindsight.env; set +a
set -a; source .env; set +a

HINDSIGHT_PORT="${HINDSIGHT_PORT:-8888}"
DB_STARTUP_TIMEOUT="${HINDSIGHT_DB_STARTUP_TIMEOUT:-120}"
API_STARTUP_TIMEOUT="${HINDSIGHT_API_STARTUP_TIMEOUT:-300}"
export HINDSIGHT_API_HOST=127.0.0.1
export HINDSIGHT_API_PORT="$HINDSIGHT_PORT"
export HINDSIGHT_API_DATABASE_URL="postgresql://hindsight:${HINDSIGHT_DB_PASSWORD}@127.0.0.1:5433/hindsight"
# Le LLM de Hindsight est le même que celui de l'agent : un seul fournisseur à changer.
export HINDSIGHT_API_LLM_PROVIDER=openai
export HINDSIGHT_API_LLM_BASE_URL="http://127.0.0.1:${LITELLM_PORT:-4000}/v1"
export HINDSIGHT_API_LLM_API_KEY="${LITELLM_KEY:?LITELLM_KEY manquante dans .env}"
export HINDSIGHT_API_LLM_MODEL="${HINDSIGHT_LLM_MODEL:-principal}"
# Embeddings locaux sur CPU : pas de GPU sur la machine, et pas d'appel réseau au modèle.
export HINDSIGHT_API_EMBEDDINGS_LOCAL_FORCE_CPU=true
# Identifiant stable : sans lui, les tâches asynchrones d'un ancien nom d'hôte restent bloquées.
export HINDSIGHT_API_WORKER_ID=hindsight-local
export PYTHONUTF8=1 PYTHONIOENCODING=utf-8

docker compose -f deploiement/hindsight.compose.yml up -d
for _ in $(seq 1 "$DB_STARTUP_TIMEOUT"); do
  docker exec hindsight-db pg_isready -U hindsight -d hindsight > /dev/null 2>&1 && break
  sleep 1
done
docker exec hindsight-db pg_isready -U hindsight -d hindsight > /dev/null 2>&1 \
  || { echo "PostgreSQL Hindsight n’est pas prêt." >&2; exit 1; }

# setsid : le service survit à la fin du shell qui l'a lancé.
setsid nohup hindsight-api --port "$HINDSIGHT_PORT" > .journaux/hindsight.log 2>&1 &
echo $! > .journaux/hindsight.pid
for _ in $(seq 1 "$API_STARTUP_TIMEOUT"); do
  curl -sf "http://127.0.0.1:${HINDSIGHT_PORT}/health" > /dev/null && break
  sleep 1
done
curl -sf "http://127.0.0.1:${HINDSIGHT_PORT}/health" > /dev/null \
  || { echo "Hindsight n'a pas démarré : voir .journaux/hindsight.log" >&2; exit 1; }
echo "Hindsight : http://127.0.0.1:${HINDSIGHT_PORT} · PostgreSQL : 127.0.0.1:5433"
