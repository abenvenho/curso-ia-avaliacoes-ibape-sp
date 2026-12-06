import json, numpy as np, pandas as pd
from protocol import block_bootstrap_diff, paired_wilcoxon, regression_metrics, moran_of_residuals, knn_weights, jittered_coords
L2 = pd.read_csv("saida/leg2_previsoes_lado_a_lado.csv", dtype={"sql": str})
L1 = pd.read_csv("saida/leg1_previsoes_lado_a_lado.csv", dtype={"sql": str})
y2, b2 = L2.y_ln.values, L2.bloco.values
y1, b1 = L1.y_ln.values, L1.bloco.values

def rm(y, p): return float(np.sqrt(np.mean((y - p) ** 2)))
def summary(y, p, blocks, ref, name):
    m = regression_metrics(y, p); d = block_bootstrap_diff(y, p, ref, blocks, "rmse_ln")
    pb = [rm(y[blocks == k], p[blocks == k]) for k in np.unique(blocks)]
    rb = [rm(y[blocks == k], ref[blocks == k]) for k in np.unique(blocks)]
    return {"modelo": name, "rmse": round(m["rmse_ln"], 4), "mape": round(m["mape_pct"], 2), "r2": round(m["r2_ln"], 3),
            "vies": round(float(np.mean(y - p)), 4), "dRMSE_vs_ref": round(d["diff"], 4),
            "IC95": [round(v, 4) for v in d["ci95"]], "blocos_melhor": int(sum(a < b for a, b in zip(pb, rb))),
            "wilcoxon_p": round(paired_wilcoxon(pb, rb)["p_value"], 4)}

out = {}
# ---- Leg 1: correlação dos erros e média
T1, N1 = L1["TabPFN-3.5 zero-shot seed 42"].values, L1["19th standard"].values
print("Leg1 corr erros:", np.corrcoef(y1 - T1, y1 - N1)[0, 1].round(3))
ws = np.linspace(0, 1, 101)
w_leg1 = ws[np.argmin([rm(y1, w * N1 + (1 - w) * T1) for w in ws])]
print("Leg1 peso ótimo do 19th (in-sample):", w_leg1)
# peso honesto na Leg 1: escolhido em 9 blocos, aplicado no 10º
pc = np.empty_like(y1)
for k in np.unique(b1):
    tr = b1 != k
    w = ws[np.argmin([rm(y1[tr], w * N1[tr] + (1 - w) * T1[tr]) for w in ws])]
    pc[~tr] = w * N1[~tr] + (1 - w) * T1[~tr]
rows = []
for name, p in [("TabPFN zero-shot s42", T1), ("19th standard", N1), ("Média 50/50", 0.5 * T1 + 0.5 * N1),
                ("Peso por validação cruzada nos blocos", pc)]:
    rows.append(summary(y1, p, b1, N1, name))
# média com as 3 sementes do TabPFN
T1m = L1[[f"TabPFN-3.5 zero-shot seed {s}" for s in (42, 43, 44)]].mean(axis=1).values
rows.append(summary(y1, T1m, b1, N1, "TabPFN média 3 sementes"))
rows.append(summary(y1, 0.5 * T1m + 0.5 * N1, b1, N1, "Média 50/50 (TabPFN 3 sementes + 19th)"))
out["leg1_ref_19th"] = rows
print(pd.DataFrame(rows).to_string(index=False))

# ---- Leg 2
for lab, tab, n19 in [("Level A", "TabPFN-3.5 zero-shot | Level A", "19th standard | Level A"),
                      ("Level A", "TabPFN-3.5 zero-shot | Level A", "19th high | Level A"),
                      ("base completa", "TabPFN-3.5 zero-shot | base completa", "19th high | base completa"),
                      ("base completa", "TabPFN-3.5 zero-shot | base completa", "19th standard | base completa"),
                      ("base completa", "TabPFN-3.5 zero-shot | base completa", "19th high [mês congelado em dez/2025] | base completa")]:
    T, N = L2[tab].values, L2[n19].values
    print(f"\nLeg2 {n19}: corr erros", np.corrcoef(y2 - T, y2 - N)[0, 1].round(3))
    rows = [summary(y2, T, b2, T, tab), summary(y2, N, b2, T, n19),
            summary(y2, 0.5 * T + 0.5 * N, b2, T, "Média 50/50"),
            summary(y2, w_leg1 * N + (1 - w_leg1) * T, b2, T, f"Peso da Leg 1 (19th={w_leg1:.2f})")]
    wo = ws[np.argmin([rm(y2, w * N + (1 - w) * T) for w in ws])]
    rows.append(summary(y2, wo * N + (1 - wo) * T, b2, T, f"Peso ótimo olhando 2026 (19th={wo:.2f}) — teto, não honesto"))
    out[f"leg2 | {n19}"] = rows
    print(pd.DataFrame(rows).to_string(index=False))
json.dump(out, open("saida/ensemble.json", "w"), indent=1, ensure_ascii=False)
