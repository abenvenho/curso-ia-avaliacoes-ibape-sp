#!/usr/bin/env bash
# Uso: K19=<training api key> scripts/19th_fit.sh <csv_treino> "<nome 2-7 palavras>" <modo: instant|standard|high|ultra> <saida.json>
set -euo pipefail
CSV="$1"; NAME="$2"; MODE="$3"; OUTJ="$4"
BYTES=$(wc -c < "$CSV" | tr -d '[:space:]'); SHA=$(sha256sum "$CSV" | cut -d' ' -f1)
REQ="${OUTJ%.json}_request.json"
jq -n --arg name "$NAME" --argjson b "$BYTES" --arg sha "$SHA" --arg mode "$MODE" --arg wait "${WAIT:-true}" '{
  name:$name, file:{content_length:$b, sha256:$sha},
  spec:{target_column:"ln_vu",
        input_columns:["area_construida_m2","area_terreno_m2","idade","padrao_nivel","dist_estacao_m","mes_idx","lat","lon","tipo_imovel"],
        output_kind:"numeric_value", training_mode:$mode},
  model_variant:"fast", wait:($wait=="true"), inline:false }' > "$REQ"
curl --fail-with-body -sS -m 170 "https://training.19th.com/v1/fit" \
  -H "Authorization: Bearer $K19" -H "Idempotency-Key: $(uuidgen)" \
  -F "request=<$REQ;type=application/json" -F "file=@$CSV;type=text/csv" > "$OUTJ"
cat "$OUTJ"
