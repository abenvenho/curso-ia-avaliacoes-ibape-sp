"""
Esquemas de validação cruzada e métricas de desempenho (padrão IAAO).

Esquemas:
  aleatoria          — KFold embaralhado. Vaza: o vizinho de andar fica no
                       treino e o imóvel no teste.
  edificio           — agrupado por prédio (building_group): nenhum prédio
                       aparece em treino e teste ao mesmo tempo.
  grade_1km          — agrupado por células de 1 km (ESQUEMA PRINCIPAL):
                       além do prédio, sai o entorno imediato.
  regioes_hackathon  — deixa de fora, uma por vez, as 10 regiões k-means do
                       hackathon (teste de estresse: região sem nenhum dado).
  temporal           — treino 2025 -> teste 2026 (feito no script 03).

Métricas, sobre a razão  R = valor previsto / preço declarado  (em R$):
  Nível (mediana de R)  — IAAO recomenda 0,90 a 1,10;
  MdAPE  — mediana de |R − 1|;      MAPE — média de |R − 1|;
  % dentro de ±10% e ±20%;
  COD    — 100 · média(|R − mediana(R)|) / mediana(R)   (uniformidade);
  PRD    — média(R) / (Σ previsto / Σ preço)            (regressividade:
           > 1,03 indica imóveis caros subavaliados);
  R² em y = ln(R$/m²).
"""
import os
import warnings

import numpy as np
import pandas as pd
from joblib import Parallel, delayed
from sklearn.model_selection import GroupKFold, KFold, LeaveOneGroupOut

from avm import config

ESQUEMAS_CV = ["aleatoria", "edificio", "grade_1km", "regioes_hackathon"]
NOME_ESQUEMA = {
    "aleatoria": "Aleatória (5 folds)",
    "edificio": "Agrupada por prédio (5 folds)",
    "grade_1km": "Grade 1 km (5 folds) — principal",
    "regioes_hackathon": "10 regiões do hackathon (estresse)",
    "temporal": "Temporal: treino 2025 → teste 2026",
}


def metricas(preco, previsto, y=None, y_hat=None):
    preco = np.asarray(preco, dtype=float)
    previsto = np.asarray(previsto, dtype=float)
    R = previsto / preco
    erro = np.abs(R - 1)
    mediana_R = np.median(R)
    saida = {
        "n": len(R),
        "nivel_mediana_razao": mediana_R,
        "MdAPE_%": 100 * np.median(erro),
        "MAPE_%": 100 * np.mean(erro),
        "dentro_10%": 100 * np.mean(erro <= 0.10),
        "dentro_20%": 100 * np.mean(erro <= 0.20),
        "COD": 100 * np.mean(np.abs(R - mediana_R)) / mediana_R,
        "PRD": np.mean(R) / (previsto.sum() / preco.sum()),
    }
    if y is not None and y_hat is not None:
        y, y_hat = np.asarray(y), np.asarray(y_hat)
        saida["R2_ln"] = 1 - np.sum((y - y_hat) ** 2) / np.sum((y - y.mean()) ** 2)
    return saida


def metricas_de_ln(df, y_hat):
    """Métricas a partir do ln(R$/m²) previsto: valor = e^ŷ × área."""
    previsto = np.exp(np.asarray(y_hat)) * df["reference_area_m2"].to_numpy()
    return metricas(df["declared_price_brl"], previsto, df["y"], y_hat)


def gerar_folds(df, esquema):
    """Lista de (índices de treino, índices de teste) para o esquema."""
    n = len(df)
    if esquema == "aleatoria":
        cv, grupos = KFold(config.N_FOLDS, shuffle=True, random_state=config.SEED), None
    elif esquema == "edificio":
        cv = GroupKFold(config.N_FOLDS, shuffle=True, random_state=config.SEED)
        grupos = df["building_group"]
    elif esquema == "grade_1km":
        cv = GroupKFold(config.N_FOLDS, shuffle=True, random_state=config.SEED)
        grupos = df["celula"]
    elif esquema == "regioes_hackathon":
        cv, grupos = LeaveOneGroupOut(), df["spatial_block"]
    else:
        raise ValueError(esquema)
    return list(cv.split(np.zeros(n), groups=grupos))


def _ajustar_e_prever(fabrica, treino, teste, i, threads):
    """Roda UM fold (num processo separado): ajusta e prevê."""
    warnings.filterwarnings("ignore")
    config.PARAMETROS_CATBOOST["thread_count"] = threads   # divide os núcleos entre os folds
    conjunto = fabrica().fit(treino)
    prev = conjunto.predict(teste)
    prev["fold"] = i
    return prev


def prever_fora_do_fold(df, esquema, fabrica, n_processos=config.N_PROCESSOS):
    """Para cada fold: ajusta um conjunto NOVO de modelos no treino do fold e
    prevê o teste do fold. Os folds rodam em paralelo (um processo cada).
    Devolve um DataFrame (uma coluna por modelo) com a previsão fora do fold
    de todas as linhas, mais a coluna 'fold'."""
    folds = gerar_folds(df, esquema)
    n_proc = max(1, min(n_processos, len(folds)))
    threads = max(1, (os.cpu_count() or 2) // n_proc)
    partes = Parallel(n_jobs=n_proc)(
        delayed(_ajustar_e_prever)(fabrica, df.iloc[idx_tr], df.iloc[idx_te], i, threads)
        for i, (idx_tr, idx_te) in enumerate(folds))
    return pd.concat(partes).loc[df.index]
