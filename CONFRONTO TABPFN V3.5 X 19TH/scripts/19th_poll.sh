#!/usr/bin/env bash
# Uso: K19=<key> bash scripts/19th_poll.sh <fit.json>   (atualiza o json até state final)
set -euo pipefail
F="$1"; S=$(jq -r .state "$F")
for i in $(seq 1 2); do
  [[ "$S" == ready || "$S" == failed || "$S" == cancelled ]] && break
  U=$(jq -r .status_url "$F"); curl --fail-with-body -sS -m 100 "https://training.19th.com${U%%\?*}?inline=false&wait_seconds=85" -H "Authorization: Bearer $K19" > "$F.tmp" && mv "$F.tmp" "$F"
  S=$(jq -r .state "$F")
done
echo "state=$S"
