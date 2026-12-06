# Reduz o CSV de previsões do 19th a: row_id, yhat_ln (média), mediana, q10, q90
import sys, json, csv
src, dst = sys.argv[1], sys.argv[2]
with open(src) as f, open(dst, "w", newline="") as g:
    r = csv.DictReader(f); w = csv.writer(g)
    w.writerow(["row_id", "yhat_ln", "q50_ln", "q10_ln", "q90_ln"])
    for i, row in enumerate(r):
        d = json.loads(row["prediction_details"]); q = d.get("q9") or [None]*9
        w.writerow([i, row["prediction"], d.get("median"), q[0], q[8]])
