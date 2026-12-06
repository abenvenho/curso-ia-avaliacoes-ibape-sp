"""
CatBoost — gradient boosting de árvores de decisão.

As árvores aprendem sozinhas interações e não linearidades (ex.: o efeito da
idade muda com o padrão) e a LOCALIZAÇÃO pelas coordenadas: cada corte em x ou
y divide o mapa em retângulos. As coordenadas rotacionadas 45° permitem cortes
na diagonal. O setor fiscal, o padrão e o uso entram como categorias nativas.

Tempo — duas formas, para comparar no teste 2026:
  "correcao": o preço é levado à data-base pelo índice do linear, o CatBoost
              aprende sem o tempo, e o índice é reaplicado na previsão.
  "ingenuo":  o mês (t) entra como variável. Árvores NÃO extrapolam: para
              qualquer mês de 2026 elas repetem o último trecho de 2025.

Early stopping: 15% das células de 1 km do treino ficam de fora para decidir
quando parar de acrescentar árvores (validação espacial interna).
"""
import numpy as np
from catboost import CatBoostRegressor, Pool
from sklearn.model_selection import GroupShuffleSplit

from avm import config

COORDENADAS = ["x_utm", "y_utm", "x_rot45", "y_rot45"]


class ModeloCatBoost:
    def __init__(self, tipologia, correcao=None, modo_tempo="correcao",
                 refit_completo=False, parametros=None, extras_numericas=(), extras_categoricas=()):
        self.tipologia = tipologia
        self.correcao = correcao            # CorrecaoTemporal (obrigatória no modo "correcao")
        self.modo_tempo = modo_tempo
        self.refit_completo = refit_completo
        self.parametros = dict(parametros or config.PARAMETROS_CATBOOST)
        numericas = [v for v in config.VARIAVEIS_NUMERICAS[tipologia]
                     if v not in ("idade2", "andar_ausente")]   # árvores não precisam
        numericas = numericas + list(extras_numericas)
        self.categoricas = config.VARIAVEIS_CATEGORICAS[tipologia] + ["setor"] + list(extras_categoricas)
        self.variaveis = numericas + COORDENADAS + self.categoricas + \
            (["t"] if modo_tempo == "ingenuo" else [])

    @property
    def nome(self):
        return "catboost" if self.modo_tempo == "correcao" else "catboost_ingenuo"

    def _pool(self, df, y=None):
        X = df[self.variaveis].copy()
        for c in self.categoricas:
            X[c] = X[c].astype(str)
        return Pool(X, label=y, cat_features=self.categoricas)

    def _alvo(self, df):
        y = df["y"].to_numpy()
        if self.modo_tempo == "correcao":
            y = self.correcao.para_data_base(y, df["t"])
        return y

    def fit(self, df):
        y = self._alvo(df)
        # separação interna para o early stopping, por células de 1 km
        separador = GroupShuffleSplit(n_splits=1, test_size=0.15, random_state=config.SEED)
        idx_ajuste, idx_parada = next(separador.split(df, groups=df["celula"]))
        modelo = CatBoostRegressor(**self.parametros)
        modelo.fit(self._pool(df.iloc[idx_ajuste], y[idx_ajuste]),
                   eval_set=self._pool(df.iloc[idx_parada], y[idx_parada]),
                   use_best_model=True)
        self.melhor_iteracao_ = int(modelo.get_best_iteration()) + 1
        if self.refit_completo:
            # modelo final: todos os dados, com ~15% a mais de árvores
            p = {k: v for k, v in self.parametros.items() if k not in ("od_type", "od_wait")}
            p["iterations"] = int(np.ceil(self.melhor_iteracao_ * 1.15))
            modelo = CatBoostRegressor(**p)
            modelo.fit(self._pool(df, y))
        self.modelo_ = modelo
        return self

    def predict(self, df):
        """ln(R$/m²) previsto na data da transação de cada linha."""
        pred = self.modelo_.predict(self._pool(df))
        if self.modo_tempo == "correcao":
            pred = self.correcao.da_data_base(pred, df["t"])
        return pred

    def importancias(self):
        return dict(zip(self.variaveis, self.modelo_.get_feature_importance()))

    def shap(self, df):
        """Valores SHAP nativos (última coluna = valor-base)."""
        return self.modelo_.get_feature_importance(self._pool(df), type="ShapValues")
