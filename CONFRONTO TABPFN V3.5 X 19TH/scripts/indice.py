"""Ajuste das previsões de 2026 por índice de preços (Índice FipeZAP venda residencial, São Paulo)."""
import json, numpy as np, pandas as pd
from protocol import block_bootstrap_diff, paired_wilcoxon, regression_metrics, moran_of_residuals, knn_weights, jittered_coords

# Índice FipeZAP — São Paulo, venda residencial, preço médio R$/m² (fonte: Fipe/Grupo OLX, via myside.com.br)
FZ = {1: 11425, 2: 11469, 3: 11494, 4: 11526, 5: 11556, 6: 11610, 7: 11667, 8: 11718, 9: 11777, 10: 11830,
      11: 11879, 12: 11897, 13: 11915, 14: 11945, 15: 11995, 16: 12019, 17: 12045, 18: 12055, 19: 12099}
ref_avg = np.mean([FZ[m] for m in range(1, 13)]); ref_dec = FZ[12]

L2 = pd.read_csv("saida/leg2_previsoes_lado_a_lado.csv", dtype={"sql": str})
g = pd.read_csv("/mnt/user-data/uploads/CONFRONTO TABPFN V3.5 X 19TH/dados/test_2026_gabarito.csv", dtype={"sql": str})
assert (g.sql.values == L2.sql.values).all()
y, blocks, mes = L2.y_ln.values, L2.bloco.values, g.mes_idx.values
w = knn_weights(jittered_coords(g))
in26 = (mes >= 13) & (mes <= 19)

def fipezap(p, ref):
    adj = np.zeros_like(p)
    adj[in26] = np.log(np.array([FZ[m] for m in mes[in26]]) / ref)
    return p + adj

def tempo_real(p):
    """Recalibração com as guias de 2026 já publicadas: no mês m, soma-se o resíduo médio dos meses 13..m-1.
    Em janeiro/2026 (sem histórico de 2026) não há correção."""
    q = p.copy()
    for m in range(14, 20):
        prev = in26 & (mes < m)
        q[mes == m] += np.mean(y[prev] - p[prev])
    return q

def oraculo(p):
    q = p.copy(); q[in26] += np.mean(y[in26] - p[in26]); return q

base = {"TabPFN-3.5 zero-shot | Level A": "TabPFN-3.5 zero-shot | Level A",
        "TabPFN-3.5 zero-shot | base completa": "TabPFN-3.5 zero-shot | base completa",
        "19th high [mês congelado] | Level A": "19th high [mês congelado em dez/2025] | Level A",
        "19th high [mês congelado] | base completa": "19th high [mês congelado em dez/2025] | base completa",
        "19th standard [mês congelado] | base completa": "19th standard [mês congelado em dez/2025] | base completa",
        "19th high (protocolo) | base completa": "19th high | base completa"}
metodos = {"sem ajuste": lambda p: p,
           "FipeZAP desde a média de 2025": lambda p: fipezap(p, ref_avg),
           "FipeZAP desde dez/2025": lambda p: fipezap(p, ref_dec),
           "Recalibração com guias anteriores de 2026": tempo_real,
           "Teto: viés médio de 2026 removido (olha o teste)": oraculo}
rows, preds = [], {}
for nome, col in base.items():
    p0 = L2[col].values
    for mn, f in metodos.items():
        p = f(p0); preds[(nome, mn)] = p
        m = regression_metrics(y, p)
        rows.append({"modelo": nome, "ajuste": mn, "rmse_ln": m["rmse_ln"], "mape_pct": m["mape_pct"],
                     "mdape_pct": m["median_ape_pct"], "r2_ln": m["r2_ln"], "vies_ln": float(np.mean(y - p)),
                     "moran_I": moran_of_residuals(y - p, w)["I"]})
res = pd.DataFrame(rows)

def comp(a, b):
    pa, pb = preds[a], preds[b]
    d = block_bootstrap_diff(y, pa, pb, blocks, "rmse_ln"); dm = block_bootstrap_diff(y, pa, pb, blocks, "mape_pct")
    ra = [np.sqrt(np.mean((y[blocks == k] - pa[blocks == k]) ** 2)) for k in range(10)]
    rb = [np.sqrt(np.mean((y[blocks == k] - pb[blocks == k]) ** 2)) for k in range(10)]
    return {"A": " | ".join(a), "B": " | ".join(b), "dRMSE": d["diff"], "IC95": d["ci95"], "dMAPE": dm["diff"],
            "blocos_A_melhor": int(sum(x < z for x, z in zip(ra, rb))), "wilcoxon_p": paired_wilcoxon(ra, rb)["p_value"]}
comps = []
for mn in list(metodos)[1:4]:
    for t in ["TabPFN-3.5 zero-shot | Level A", "TabPFN-3.5 zero-shot | base completa"]:
        comps.append(comp((t, mn), (t, "sem ajuste")))
    comps.append(comp(("19th high [mês congelado] | Level A", mn), ("TabPFN-3.5 zero-shot | Level A", mn)))
    comps.append(comp(("19th high [mês congelado] | base completa", mn), ("TabPFN-3.5 zero-shot | base completa", mn)))
cdf = pd.DataFrame(comps)
res.to_csv("saida/indice_metricas.csv", index=False); cdf.to_csv("saida/indice_comparacoes.csv", index=False)
pd.set_option("display.width", 250, "display.max_colwidth", 70)
print(f"ref média 2025 = {ref_avg:.0f}; fator jan–jul/2026 vs média 2025: {np.log(FZ[13]/ref_avg):+.4f} a {np.log(FZ[19]/ref_avg):+.4f}; vs dez/2025: {np.log(FZ[13]/ref_dec):+.4f} a {np.log(FZ[19]/ref_dec):+.4f}")
print(res.round(4).to_string(index=False)); print(); print(cdf.round(4).to_string(index=False))
# viés por mês após ajuste
for nome in ["TabPFN-3.5 zero-shot | base completa", "19th high [mês congelado] | base completa"]:
    for mn in ["sem ajuste", "FipeZAP desde a média de 2025", "Recalibração com guias anteriores de 2026"]:
        p = preds[(nome, mn)]
        print(nome, "|", mn, [round(float(np.mean(y[mes == m] - p[mes == m])), 3) for m in range(13, 20)])
