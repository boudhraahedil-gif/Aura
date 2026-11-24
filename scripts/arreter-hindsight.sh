#!/usr/bin/env bash
# Arrête Hindsight puis son PostgreSQL (les données restent dans le volume Docker).
set +e
cd "$(dirname "$0")/.."
if [ -f .journaux/hindsight.pid ]; then
  kill "$(cat .journaux/hindsight.pid)" 2>/dev/null
  rm -f .journaux/hindsight.pid
fi
docker compose -f deploiement/hindsight.compose.yml down
echo "Hindsight arrêté"
