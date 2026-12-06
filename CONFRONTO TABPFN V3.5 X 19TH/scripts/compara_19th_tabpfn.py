#!/usr/bin/env python3
"""
Confronto TabPFN-3.5 x 19th — ITBI São Paulo, mesmas bases e mesmas 9 features (T0).

Protocolo idêntico ao do repositório do Hackathon (src/protocol.py):
  Leg 2 (fora do tempo): treino em 2025 (Level A 24.000 ou base completa 82.187),
        teste nas 47.810 transações de 2026.
  Leg 1 (blocos espaciais): validação cruzada deixando um bloco K-means de fora,
        Level A (24.000 linhas de 2025).
Métricas em ln(R$/m²): RMSE, MAE, R²; MAPE e MdAPE no nível de preço; viés médio
(observado − previsto); I de Moran dos resíduos (k-NN-8, coordenadas UTM com jitter
sub-métrico, como no protocolo). Comparações pareadas: blocos vencidos, Wilcoxon
sobre os 10 blocos e bootstrap por blocos da diferença agregada (A − B).

Uso: python compara_19th_tabpfn.py <dir_confronto> <dir_hackathon> <dir_saida>
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from protocol import (block_bootstrap_diff, jittered_coords, knn_weights,
                      moran_of_residuals, paired_wilcoxon, regression_metrics)

C, H, OUT = (Path(p) for p in sys.argv[1:4])
OUT.mkdir(parents=True, exist_ok=True)
R19 = C / "resultados"
RH = H / "results"


def metrics(y, p):
    m = regression_metrics(y, p)
    m["bias_ln"] = float(np.mean(y - p))
    return m


def per_block(y, p, blocks):
    return {int(b): regression_metrics(y[blocks == b], p[blocks == b])
            for b in np.unique(blocks)}


def compare(y, pa, pb, blocks):
    ba, bb = per_block(y, pa, blocks), per_block(y, pb, blocks)
    ks = sorted(ba)
    ra = [ba[k]["rmse_ln"] for k in ks]
    rb = [bb[k]["rmse_ln"] for k in ks]
    return {
        "delta_rmse": block_bootstrap_diff(y, pa, pb, blocks, "rmse_ln"),
        "delta_mape": block_bootstrap_diff(y, pa, pb, blocks, "mape_pct"),
        "wilcoxon_rmse": paired_wilcoxon(ra, rb),
        "blocos_A_melhor": int(sum(a < b for a, b in zip(ra, rb))),
        "rmse_por_bloco_A": ra, "rmse_por_bloco_B": rb,
    }


def verdict(c):
    lo, hi = c["delta_rmse"]["ci95"]
    if hi < 0:
        return "19th vence"
    if lo > 0:
        return "TabPFN vence"
    return "empate"


# ---------------------------------------------------------------- Leg 2
g = pd.read_csv(C / "dados/test_2026_gabarito.csv", dtype={"sql": str})
y = g["ln_vu"].to_numpy()
blocks = g["bloco"].to_numpy()
w_test = knn_weights(jittered_coords(g))

def tab(f):
    d = pd.read_csv(RH / f, dtype={"sql": str})
    assert (d["sql"].to_numpy() == g["sql"].to_numpy()).all()
    return d["yhat_ln"].to_numpy()

def n19(tag):
    d = pd.read_csv(R19 / f"pred_19th_{tag}.csv")
    assert len(d) == len(g) and (d["row_id"].to_numpy() == np.arange(len(g))).all()
    return d

oot = {
    "TabPFN-3.5 zero-shot | Level A": ("level_a", tab("oot_pred_tabpfn_t0_level_a_seed42.csv")),
    "TabPFN-3.5 thinking medium | Level A": ("level_a", tab("oot_pred_tabpfn_t0_think_medium_level_a_seed42.csv")),
    "TabPFN-3.5 zero-shot | base completa": ("full", tab("oot_pred_tabpfn_t0_full_seed42.csv")),
}
quant = {}
for base, lab in [("level_a", "Level A"), ("full", "base completa")]:
    for mode in ["standard", "high", "ultra"]:
        for suf, nome in [("", ""), ("_mes12", " [mês congelado em dez/2025]")]:
            tag = f"{base}_{mode}{suf}"
            if (R19 / f"pred_19th_{tag}.csv").exists():
                d = n19(tag)
                k = f"19th {mode}{nome} | {lab}"
                oot[k] = (base, d["yhat_ln"].to_numpy())
                quant[k] = d

rows, comps = [], {}
months_ahead = np.clip(g["mes_idx"].to_numpy() - 12, 0, 7)
for k, (base, p) in oot.items():
    m = metrics(y, p)
    m["moran_I"] = moran_of_residuals(y - p, w_test)["I"]
    if k in quant:
        q = quant[k]
        m["cobertura_80pct"] = float(np.mean((y >= q["q10_ln"]) & (y <= q["q90_ln"])))
        m["largura_80pct_ln"] = float(np.mean(q["q90_ln"] - q["q10_ln"]))
    for mm in range(1, 8):
        sel = months_ahead == mm
        m[f"vies_mes+{mm}"] = float(np.mean(y[sel] - p[sel]))
    for t in ["apartment", "house", "commercial"]:
        sel = g["tipo_imovel"].to_numpy() == t
        m[f"rmse_{t}"] = float(np.sqrt(np.mean((y[sel] - p[sel]) ** 2)))
    rows.append({"modelo": k, "treino": base, **m})
    if k.startswith("19th"):
        ref = "TabPFN-3.5 zero-shot | Level A" if base == "level_a" else "TabPFN-3.5 zero-shot | base completa"
        c = compare(y, p, oot[ref][1], blocks)
        c["A"], c["B"], c["veredito"] = k, ref, verdict(c)
        comps[f"{k}  vs  {ref}"] = c
leg2 = pd.DataFrame(rows)

# ---------------------------------------------------------------- Leg 1
la = pd.read_csv(H / "data/itbi_sp_2025_level_a.csv", dtype={"sql": str})
yl = la["ln_vu"].to_numpy()
bl = la["bloco"].to_numpy()
w_la = knn_weights(jittered_coords(la))
p19 = np.full(len(la), np.nan)
for b in range(10):
    f = R19 / ("pred_19th_leg1_b0_final.csv" if b == 0 else f"pred_19th_leg1_b{b}.csv")
    d = pd.read_csv(f)
    assert len(d) == (bl == b).sum()
    p19[bl == b] = d["yhat_ln"].to_numpy()
assert not np.isnan(p19).any()

def oof(f):
    d = pd.read_csv(RH / f, dtype={"sql": str})
    assert (d["sql"].to_numpy() == la["sql"].to_numpy()).all()
    return d["yhat_ln"].to_numpy()

leg1_models = {
    "19th standard": p19,
    "TabPFN-3.5 zero-shot seed 42": oof("oof_tabpfn_t0_2025_level_a_seed42.csv"),
    "TabPFN-3.5 zero-shot seed 43": oof("oof_tabpfn_t0_2025_level_a_seed43.csv"),
    "TabPFN-3.5 zero-shot seed 44": oof("oof_tabpfn_t0_2025_level_a_seed44.csv"),
    "TabPFN-3.5 thinking medium": oof("oof_tabpfn_t0_think_medium_2025_level_a_seed42.csv"),
}
rows1 = []
for k, p in leg1_models.items():
    m = metrics(yl, p)
    m["moran_I"] = moran_of_residuals(yl - p, w_la)["I"]
    rows1.append({"modelo": k, **m})
leg1 = pd.DataFrame(rows1)
comps1 = {}
for k in list(leg1_models)[1:]:
    c = compare(yl, p19, leg1_models[k], bl)
    c["A"], c["B"], c["veredito"] = "19th standard", k, verdict(c)
    comps1[f"19th standard  vs  {k}"] = c

# ---------------------------------------------------------------- saída
leg2.to_csv(OUT / "leg2_fora_do_tempo_metricas.csv", index=False)
leg1.to_csv(OUT / "leg1_blocos_espaciais_metricas.csv", index=False)
json.dump({"leg2": comps, "leg1": comps1}, open(OUT / "comparacoes_pareadas.json", "w"),
          indent=1, ensure_ascii=False)
pd.DataFrame({"row_id": np.arange(len(g)), "sql": g["sql"], "bloco": blocks, "y_ln": y,
              **{k: v[1] for k, v in oot.items()}}).to_csv(OUT / "leg2_previsoes_lado_a_lado.csv", index=False)
pd.DataFrame({"sql": la["sql"], "bloco": bl, "y_ln": yl, **leg1_models}).to_csv(
    OUT / "leg1_previsoes_lado_a_lado.csv", index=False)

pd.set_option("display.width", 250, "display.max_columns", 30)
cols = ["modelo", "rmse_ln", "mape_pct", "r2_ln", "bias_ln", "moran_I"]
print(leg2[cols + [c for c in ["cobertura_80pct"] if c in leg2]].round(4).to_string(index=False))
print()
print(leg1[cols].round(4).to_string(index=False))
print()
for d in (comps, comps1):
    for k, c in d.items():
        print(f"{k}: dRMSE {c['delta_rmse']['diff']:+.4f} IC95 [{c['delta_rmse']['ci95'][0]:+.4f}, "
              f"{c['delta_rmse']['ci95'][1]:+.4f}] | dMAPE {c['delta_mape']['diff']:+.2f} | "
              f"19th melhor em {c['blocos_A_melhor']}/10 | Wilcoxon p={c['wilcoxon_rmse'].get('p', c['wilcoxon_rmse'])} | {c['veredito']}")
