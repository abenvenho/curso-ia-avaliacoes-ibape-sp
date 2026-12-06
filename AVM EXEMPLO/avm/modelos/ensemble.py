"""
Conjunto de modelos e ensemble.

ConjuntoDeModelos: ajusta, para UMA tipologia, todos os modelos de uma vez
(linear A, linear B, CatBoost, SAR nas duas variantes de W e, se pedido, as
versões "ingênuas" quanto ao tempo). A ordem importa: o linear B é ajustado
primeiro porque o seu coeficiente de tempo (g) é o índice usado para levar os
preços à data-base nos outros modelos.

PesosEnsemble: combina as previsões (em ln) com pesos não negativos que
somam 1, estimados por NNLS sobre previsões FORA DO FOLD — nunca sobre
previsões dentro da amostra, que favoreceriam o modelo que mais "decora".
"""
import contextlib
import io

import numpy as np
import pandas as pd
from scipy.optimize import nnls

from avm.dados import CorrecaoTemporal
from avm.modelos.catboost_modelo import ModeloCatBoost
from avm.modelos.linear import ModeloLinear
from avm.modelos.sar import ModeloSAR

MODELOS_PADRAO = ["linear_A", "linear_B", "catboost", "sar", "sar_outros_predios"]
MODELOS_INGENUOS = ["linear_B_ingenuo", "catboost_ingenuo", "sar_ingenuo",
                    "sar_outros_predios_ingenuo"]


def versao_ingenua(nome):
    """Nome da versão "ingênua" no tempo de um modelo do ensemble."""
    return f"{nome}_ingenuo"


class ConjuntoDeModelos:
    def __init__(self, tipologia, modelos=MODELOS_PADRAO, incluir_ingenuos=False,
                 refit_catboost=False):
        self.tipologia = tipologia
        self.nomes = list(modelos) + (MODELOS_INGENUOS if incluir_ingenuos else [])
        self.refit_catboost = refit_catboost

    def _criar(self, nome):
        tip, c = self.tipologia, self.correcao_
        fabrica = {
            "linear_A": lambda: ModeloLinear(tip, com_localizacao=False),
            "catboost": lambda: ModeloCatBoost(tip, c, "correcao", self.refit_catboost),
            "sar": lambda: ModeloSAR(tip, c, "knn"),
            "sar_outros_predios": lambda: ModeloSAR(tip, c, "knn_outros_predios"),
            "linear_B_ingenuo": lambda: ModeloLinear(tip, com_localizacao=True, com_tendencia=False),
            "catboost_ingenuo": lambda: ModeloCatBoost(tip, None, "ingenuo", self.refit_catboost),
            "sar_ingenuo": lambda: ModeloSAR(tip, None, "knn"),
            "sar_outros_predios_ingenuo": lambda: ModeloSAR(tip, None, "knn_outros_predios"),
        }
        return fabrica[nome]()

    def fit(self, df):
        self.modelos_ = {}
        # 1) linear B -> índice temporal (g)
        linear_b = ModeloLinear(self.tipologia, com_localizacao=True).fit(df)
        self.modelos_["linear_B"] = linear_b
        self.correcao_ = CorrecaoTemporal(linear_b.taxa_mensal)
        # 2) demais modelos
        for nome in self.nomes:
            if nome == "linear_B":
                continue
            with contextlib.redirect_stdout(io.StringIO()):   # o spreg imprime mensagens
                self.modelos_[nome] = self._criar(nome).fit(df)
        return self

    def predict(self, df):
        """DataFrame com uma coluna de ln(R$/m²) previsto por modelo."""
        return pd.DataFrame({nome: m.predict(df) for nome, m in self.modelos_.items()},
                            index=df.index)[self.nomes]


class PesosEnsemble:
    """Pesos ≥ 0 que somam 1 (NNLS normalizado)."""

    def __init__(self, modelos):
        self.modelos = list(modelos)

    def fit(self, previsoes, y):
        P = previsoes[self.modelos].to_numpy()
        pesos, _ = nnls(P, np.asarray(y))
        self.pesos_ = pd.Series(pesos / pesos.sum(), index=self.modelos)
        self.pesos_brutos_ = pd.Series(pesos, index=self.modelos)
        return self

    def predict(self, previsoes, pesos=None):
        p = self.pesos_ if pesos is None else pesos
        return previsoes[self.modelos].to_numpy() @ p[self.modelos].to_numpy()

    def predict_media_simples(self, previsoes):
        return previsoes[self.modelos].mean(axis=1).to_numpy()
