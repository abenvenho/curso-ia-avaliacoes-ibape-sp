#!/usr/bin/env bash
# Um passo do gerenciador da Leg 1 (validação por blocos): consulta, submete e prevê o que estiver pendente.
cd "$(dirname "$0")/.."; R=resultados
for b in 0 1 2 3 4 5 6 7 8 9; do
  F=$R/fit_leg1_b$b.json
  RID=$(jq -r '.run_id // empty' $F 2>/dev/null)
  if [[ -z "$RID" ]]; then
    if [[ -z "$SUBMITTED" ]]; then
      WAIT=false bash scripts/19th_fit.sh dados/leg1_blocos/train_sem_bloco$b.csv "ITBI SP leg1 bloco $b" standard $F >/dev/null 2>&1
      echo "b$b submit: $(jq -c '{state, err: .error.code}' $F)"; SUBMITTED=1
    fi
    continue
  fi
  S=$(jq -r .state $F)
  if [[ "$S" != ready && "$S" != failed ]]; then
    curl -sS -m 30 "https://training.19th.com/v1/fit/$RID?inline=false&wait_seconds=0" -H "Authorization: Bearer $K19" > $F.tmp && jq -e .run_id $F.tmp >/dev/null && mv $F.tmp $F
    S=$(jq -r .state $F)
  fi
  if [[ "$S" == ready && ! -f $R/pred_19th_leg1_b$b.csv ]]; then bash scripts/19th_predict.sh leg1_b$b dados/leg1_blocos/test_bloco$b.csv >/dev/null 2>&1; fi
  echo "b$b $S pred=$([[ -f $R/pred_19th_leg1_b$b.csv ]] && echo ok || echo -)"
done
