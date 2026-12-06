"""
Regressão linear (MQO / OLS) — o modelo "clássico" da NBR 14653-2.

    y = ln(R$/m²) = β0 + β1·ln_area + β2·idade + ... + efeitos de padrão
                    [+ efeitos fixos de setor fiscal]  (versão B)
                    + g·t   (tendência temporal mensal)

Duas versões:
  A — sem localização: serve para mostrar que os resíduos ficam
      espacialmente correlacionados (I de Moran alto).
  B — com efeito fixo de setor fiscal: a localização entra como uma dummy
      por setor.

Variáveis categóricas (padrão, uso, setor) viram dummies. A categoria mais
frequente é a referência. Categorias raras viram "outros". Uma categoria que
não existia no treino (ex.: setor sem vendas) recebe o EFEITO MÉDIO das
categorias, ponderado pela frequência no treino — por isso o modelo sempre
consegue prever, inclusive na validação por regiões.
"""
import numpy as np
import pandas as pd
from scipy import stats

from avm import config


# ===========================================================================
# Construtor da matriz de regressores (usado também pelo SAR)
# ===========================================================================
class ConstrutorMatriz:
    """Transforma o DataFrame de imóveis na matriz X de regressores.

    Aprende no treino (ajustar) e aplica igual em qualquer outro conjunto
    (transformar): mesmas colunas, mesmas categorias, mesma imputação."""

    def __init__(self, numericas, categoricas, com_constante=True, min_obs=None):
        self.numericas = list(numericas)
        self.categoricas = list(categoricas)
        self.com_constante = com_constante
        # mínimo de observações por categoria (o setor tem regra própria)
        self.min_obs = min_obs or {}

    def ajustar(self, df):
        # imputação do andar (mediana do treino) — o indicador andar_ausente
        # entra junto para o modelo "saber" que o valor foi imputado
        self.medianas_ = {v: float(df[v].median()) for v in self.numericas}
        self.niveis_ = {}       # níveis com dummy própria (sem a referência)
        self.referencia_ = {}
        self.frequencias_ = {}  # freq. no treino de cada dummy (p/ desconhecidos)
        self.vistos_ = {}       # todos os valores que apareceram no treino
        for c in self.categoricas:
            self.vistos_[c] = set(df[c].astype(str).unique())
            minimo = self.min_obs.get(c, config.MIN_OBS_CATEGORIA)
            contagem = df[c].astype(str).value_counts()
            comuns = list(contagem[contagem >= minimo].index)
            valores = self._agrupar_raros(df[c], comuns)
            contagem = valores.value_counts()
            referencia = contagem.index[0]          # a mais frequente
            niveis = sorted(n for n in contagem.index if n != referencia)
            self.referencia_[c] = referencia
            self.niveis_[c] = {"comuns": comuns, "dummies": niveis}
            self.frequencias_[c] = np.array([(valores == n).mean() for n in niveis])
        self.colunas_ = self.transformar(df).columns.tolist()
        return self

    @staticmethod
    def _agrupar_raros(serie, comuns):
        s = serie.astype(str)
        return s.where(s.isin(comuns), "outros")

    def transformar(self, df):
        X = pd.DataFrame(index=df.index)
        if self.com_constante:
            X["const"] = 1.0
        for v in self.numericas:
            X[v] = df[v].astype(float).fillna(self.medianas_[v])
        for c in self.categoricas:
            info = self.niveis_[c]
            s = df[c].astype(str)
            desconhecido = ~s.isin(self.vistos_[c])
            valores = self._agrupar_raros(s, info["comuns"])
            bloco = np.column_stack([(valores == n).to_numpy(float) for n in info["dummies"]]) \
                if info["dummies"] else np.zeros((len(df), 0))
            # categoria nunca vista: dummies = frequências do treino (efeito médio)
            if desconhecido.any() and bloco.shape[1]:
                bloco[desconhecido.to_numpy()] = self.frequencias_[c]
            nomes = [f"{c}[{n}]" for n in info["dummies"]]
            X = pd.concat([X, pd.DataFrame(bloco, index=df.index, columns=nomes)], axis=1)
        return X


# ===========================================================================
# Modelo linear
# ===========================================================================
class ModeloLinear:
    """Regressão linear por tipologia.

    com_localizacao: False = versão A; True = versão B (efeito fixo de setor).
    com_tendencia:   inclui t (meses desde jan/2025) como regressor. É o que
                     permite ao linear projetar preços para 2026. Sem ela temos
                     a versão "ingênua" (preço médio do período de treino).
    """

    def __init__(self, tipologia, com_localizacao=True, com_tendencia=True,
                 extras_numericas=(), extras_categoricas=()):
        self.tipologia = tipologia
        self.com_localizacao = com_localizacao
        self.com_tendencia = com_tendencia
        numericas = config.VARIAVEIS_NUMERICAS[tipologia] + list(extras_numericas) + \
            (["t"] if com_tendencia else [])
        categoricas = config.VARIAVEIS_CATEGORICAS[tipologia] + list(extras_categoricas) + \
            (["setor"] if com_localizacao else [])
        self.construtor = ConstrutorMatriz(numericas, categoricas,
                                           min_obs={"setor": config.MIN_OBS_SETOR})

    @property
    def nome(self):
        return "linear_B" if self.com_localizacao else "linear_A"

    # ------------------------------------------------------------------
    def fit(self, df):
        import statsmodels.api as sm      # só no ajuste: o app usa os coeficientes gravados

        self.construtor.ajustar(df)
        X = self.construtor.transformar(df)
        y = df["y"].to_numpy()
        resultado = sm.OLS(y, X).fit()
        # guardamos só o essencial (o objeto completo do statsmodels carrega
        # a matriz X inteira e ocuparia centenas de MB no disco)
        self.coeficientes_ = resultado.params
        self.covariancia_ = resultado.cov_params().to_numpy()
        self.sigma2_ = float(resultado.scale)     # variância dos resíduos
        self.gl_residuos_ = float(resultado.df_resid)
        self.n_ = int(resultado.nobs)
        self.medias_X_ = X.mean()                 # x̄ de cada regressor (para o SHAP exato)
        self.resultado_ = resultado               # só em memória (ver __getstate__)
        return self

    def __getstate__(self):
        estado = self.__dict__.copy()
        estado.pop("resultado_", None)
        return estado

    @property
    def taxa_mensal(self):
        """Coeficiente da tendência temporal (variação de ln(R$/m²) por mês)."""
        return float(self.coeficientes_.get("t", 0.0))

    # ------------------------------------------------------------------
    def predict(self, df):
        """ln(R$/m²) previsto na data da transação de cada linha."""
        X = self.construtor.transformar(df).to_numpy()
        return X @ self.coeficientes_.to_numpy()

    def intervalos(self, df, nivel=0.80):
        """Intervalos clássicos (em ln):
           IC  = intervalo de confiança da ESTIMATIVA CENTRAL (a média);
           IP  = intervalo de PREDIÇÃO de um imóvel individual.
        IC: ŷ ± t · √(x'Σx)        IP: ŷ ± t · √(x'Σx + σ²)"""
        X = self.construtor.transformar(df).to_numpy()
        y_hat = X @ self.coeficientes_.to_numpy()
        var_media = np.einsum("ij,jk,ik->i", X, self.covariancia_, X)
        t_crit = stats.t.ppf(0.5 + nivel / 2, self.gl_residuos_)
        ep_media = np.sqrt(var_media)
        ep_pred = np.sqrt(var_media + self.sigma2_)
        return pd.DataFrame({
            "y_hat": y_hat,
            "ic_inf": y_hat - t_crit * ep_media, "ic_sup": y_hat + t_crit * ep_media,
            "ip_inf": y_hat - t_crit * ep_pred, "ip_sup": y_hat + t_crit * ep_pred,
        }, index=df.index)

    # ------------------------------------------------------------------
    def diagnosticos(self):
        """Estatísticas no estilo do relatório da NBR 14653-2 (só logo após
        o fit, com o resultado completo em memória)."""
        from statsmodels.stats.diagnostic import het_breuschpagan
        from statsmodels.stats.stattools import jarque_bera

        r = self.resultado_
        X = r.model.exog
        jb, jb_p, assimetria, curtose = jarque_bera(r.resid)
        bp, bp_p, _, _ = het_breuschpagan(r.resid, X)
        # Distância de Cook: D = e² / (k·s²) · h / (1−h)²
        xtx_inv = self.covariancia_ / self.sigma2_
        h = np.einsum("ij,jk,ik->i", X, xtx_inv, X)
        k = X.shape[1]
        cook = r.resid ** 2 / (k * self.sigma2_) * h / (1 - h) ** 2
        return {
            "n": self.n_, "k": k, "r2": r.rsquared, "r2_ajustado": r.rsquared_adj,
            "F": r.fvalue, "p_F": r.f_pvalue, "erro_padrao_residuos": np.sqrt(self.sigma2_),
            "jarque_bera": jb, "p_jarque_bera": jb_p, "assimetria": assimetria,
            "curtose": curtose, "breusch_pagan": bp, "p_breusch_pagan": bp_p,
            "cook": cook, "n_cook_acima_4n": int((cook > 4 / self.n_).sum()),
            "cook_max": float(cook.max()),
        }

    def tabela_coeficientes(self, incluir_setores=False):
        """Coeficientes com t e p. Os efeitos de setor são omitidos por padrão
        (são centenas); o relatório os resume."""
        r = self.resultado_
        tab = pd.DataFrame({"coeficiente": r.params, "erro_padrao": r.bse,
                            "t": r.tvalues, "p_valor": r.pvalues})
        tab["efeito_pct"] = 100 * (np.exp(tab["coeficiente"]) - 1)
        if not incluir_setores:
            tab = tab[~tab.index.str.startswith("setor[")]
        return tab

    def vif(self):
        """Fator de inflação da variância das variáveis numéricas:
        VIF_j = diagonal da inversa da matriz de correlação dos regressores."""
        X = self.resultado_.model.exog[:, 1:]          # sem a constante
        nomes = self.construtor.colunas_[1:]
        variaveis = X.std(axis=0) > 0
        R = np.corrcoef(X[:, variaveis], rowvar=False)
        vif = np.diag(np.linalg.pinv(R))
        serie = pd.Series(vif, index=np.array(nomes)[variaveis])
        return serie[[n for n in self.construtor.numericas if n in serie.index]]
