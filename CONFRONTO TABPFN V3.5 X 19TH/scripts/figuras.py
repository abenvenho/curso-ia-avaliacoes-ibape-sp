import json, sys
from pathlib import Path
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

S = Path(sys.argv[1])
TXT, TXT2, GRID = "#0b0b0b", "#52514e", "#e4e3df"
C19, CTAB, C3, C4 = "#2a78d6", "#eb6834", "#1baf7a", "#6250d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID,
                     "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2,
                     "axes.spines.top": False, "axes.spines.right": False})
comp = json.load(open(S / "comparacoes_pareadas.json"))

# Fig 1 — ΔRMSE por bloco
pairs = [("leg1", "19th standard  vs  TabPFN-3.5 zero-shot seed 42",
          "Bairro nunca visto (Leg 1, Level A)\n19th standard − TabPFN-3.5 zero-shot"),
         ("leg2", "19th standard | Level A  vs  TabPFN-3.5 zero-shot | Level A",
          "Um ano à frente, treino Level A (Leg 2)\n19th standard − TabPFN-3.5 zero-shot"),
         ("leg2", "19th high | base completa  vs  TabPFN-3.5 zero-shot | base completa",
          "Um ano à frente, treino base completa (Leg 2)\n19th high − TabPFN-3.5 zero-shot")]
fig, axs = plt.subplots(1, 3, figsize=(14, 4.6), sharey=True)
for ax, (leg, key, title) in zip(axs, pairs):
    c = comp[leg][key]
    d = np.array(c["rmse_por_bloco_A"]) - np.array(c["rmse_por_bloco_B"])
    cols = [C19 if v < 0 else CTAB for v in d]
    ax.bar(range(10), d, color=cols, width=0.7, edgecolor="white", linewidth=2)
    ax.axhline(0, color=TXT2, lw=1)
    ax.set_xticks(range(10)); ax.set_xlabel("bloco espacial")
    ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
    lo, hi = c["delta_rmse"]["ci95"]
    ax.set_title(title + f"\nΔRMSE agregado {c['delta_rmse']['diff']:+.4f}, IC95% [{lo:+.4f}; {hi:+.4f}]\n"
                 f"19th melhor em {c['blocos_A_melhor']}/10", fontsize=9.5, color=TXT, loc="left")
axs[0].set_ylabel("Δ RMSE em ln (19th − TabPFN)")
fig.text(0.01, 0.005, "Azul: 19th com erro menor no bloco · Laranja: TabPFN-3.5 com erro menor",
         color=TXT2, fontsize=9)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(S / "fig1_delta_rmse_por_bloco.png", dpi=160)

# Fig 2 — viés por meses à frente (base completa)
m = pd.read_csv(S / "leg2_fora_do_tempo_metricas.csv").set_index("modelo")
series = [("TabPFN-3.5 zero-shot | base completa", "TabPFN-3.5 zero-shot", CTAB),
          ("19th standard | base completa", "19th standard", C19),
          ("19th high | base completa", "19th high", C3),
          ("19th high [mês congelado em dez/2025] | base completa", "19th high, mês congelado", C4)]
if "19th ultra | base completa" in m.index:
    series.insert(3, ("19th ultra | base completa", "19th ultra", "#eda100"))
x = np.arange(1, 8)
fig, ax = plt.subplots(figsize=(8.5, 4.4))
for k, lab, col in series:
    v = [m.loc[k, f"vies_mes+{i}"] for i in x]
    ax.plot(x, v, color=col, lw=2, marker="o", ms=5, label=lab)
    ax.annotate(lab, (7, v[-1]), xytext=(6, 0), textcoords="offset points", va="center",
                fontsize=8.5, color=TXT2)
ax.axhline(0, color=TXT2, lw=1)
ax.set_xlim(0.7, 9.6); ax.set_xticks(x); ax.set_xticklabels([f"+{i}" for i in x])
ax.set_xlabel("meses após dez/2025 (transações de 2026; o mês +7 tem só 110 transações)")
ax.set_ylabel("viés médio em ln (observado − previsto)")
ax.grid(axis="y", color=GRID, lw=0.8); ax.set_axisbelow(True)
ax.set_title("Treino na base completa de 2025: o viés do 19th cresce com a distância ao último mês de treino",
             fontsize=10, color=TXT, loc="left")
ax.legend(frameon=False, fontsize=8.5, loc="upper left")
fig.tight_layout()
fig.savefig(S / "fig2_vies_por_mes.png", dpi=160)
print("ok")
