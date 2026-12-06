#!/usr/bin/env bash
# Uso: K19=<key> bash scripts/19th_batch.sh <fit.json> <csv_inputs> <saida_prefixo>
set -euo pipefail
FIT="$1"; CSV="$2"; OUT="$3"
MID=$(jq -r .model.model_id "$FIT"); VID=$(jq -r .model.model_version_id "$FIT")
echo '{"wait":true,"inline":false}' > "${OUT}_request.json"
curl --fail-with-body -sS -m 170 "https://inference.get19th.com/v1/models/$MID/versions/$VID/batch" \
  -H "Authorization: Bearer $K19" -H "Idempotency-Key: $(uuidgen)" \
  -F "request=<${OUT}_request.json;type=application/json" -F "file=@$CSV;type=text/csv" > "/tmp/$(basename "$OUT")_batch.json"; cp "/tmp/$(basename "$OUT")_batch.json" "${OUT}_batch.json" 2>/dev/null || cp "/tmp/$(basename "$OUT")_batch.json" "${OUT}_batch_r.json" || true
cat "/tmp/$(basename "$OUT")_batch.json"; echo
