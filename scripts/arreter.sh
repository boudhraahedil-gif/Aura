#!/usr/bin/env bash
cd "$(dirname "$0")/.."
for f in .journaux/opencode.pid .journaux/litellm.pid; do [ -f "$f" ] && kill "$(cat "$f")" 2>/dev/null; rm -f "$f"; done
echo "arrêté"
