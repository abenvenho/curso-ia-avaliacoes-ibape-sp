#!/usr/bin/env bash
# Uso: K19=<key> bash scripts/19th_predict.sh <tag_do_fit> [csv_inputs] [tag_saida]
#   usa resultados/fit_<tag_do_fit>.json; grava resultados/pred_19th_<tag_saida>.csv
set -euo pipefail
T="$1"; IN="${2:-dados/test_2026_T0.csv}"; O="${3:-$1}"; cd "$(dirname "$0")/.."
FIT="resultados/fit_$T.json"; MID=$(jq -r .model.model_id "$FIT"); VID=$(jq -r .model.model_version_id "$FIT")
B="/tmp/batch_$O.json"; echo '{"wait":true,"inline":false}' > /tmp/req_$O.json
curl --fail-with-body -sS -m 170 "https://inference.get19th.com/v1/models/$MID/versions/$VID/batch" \
  -H "Authorization: Bearer $K19" -H "Idempotency-Key: $(uuidgen)" \
  -F "request=</tmp/req_$O.json;type=application/json" -F "file=@$IN;type=text/csv" > "$B"
[[ $(jq -r .state "$B") == ready ]] || { echo "batch state: $(jq -c '{state,error}' "$B")"; exit 1; }
curl -sS -m 120 -o "/tmp/raw_$O.csv" "$(jq -r .download.url "$B")"
[[ $(sha256sum "/tmp/raw_$O.csv" | cut -d' ' -f1) == $(jq -r .download.sha256 "$B") ]] || { echo sha mismatch; exit 1; }
python3 scripts/19th_slim.py "/tmp/raw_$O.csv" "resultados/pred_19th_$O.csv"
jq 'del(.download.url)' "$B" > "resultados/brutos/batch_$O.json" || true
rm -f "/tmp/raw_$O.csv"; echo "ok $O"
