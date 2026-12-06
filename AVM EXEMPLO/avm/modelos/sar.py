"""
SAR — modelo de defasagem espacial (spatial lag):

    y = ρ·Wy + Xβ + ε

Wy = média do ln(R$/m²) dos k = 10 vizinhos mais próximos. A localização
entra por ρ·Wy: "o preço dos vizinhos explica parte do meu preço". Não há
efeito fixo de setor; X tem só as características do imóvel.

Estimação: 2SLS / GMM (spreg.GM_Lag), que escala bem para dezenas de
milhares de vendas. Os instrumentos de Wy são WX (características médias
dos vizinhos). O 2SLS supõe que as características dos vizinhos afetam o
meu preço SÓ através do preço deles. Quando essa hipótese falha, ρ pode sair
fora do intervalo admissível (−1, 1) — aconteceu com as casas (ρ ≈ 1,2):
tamanho de lote e condomínio dos vizinhos sinalizam diretamente a qualidade
do bairro. Regra adotada: se o ρ do 2SLS sair de (−1, 1), o modelo é
reestimado por MÁXIMA VEROSSIMILHANÇA (spreg.ML_Lag, método LU), que não usa
instrumentos e respeita o limite. O estimador usado fica registrado.

Previsão FORA da amostra (não existe pronta no spreg — implementada aqui):
para um imóvel novo, Wy é a média do y dos seus k vizinhos NO CONJUNTO DE
TREINO:
    ŷ = β0 + xβ + ρ · média(y dos k vizinhos do treino)
Na validação cruzada os vizinhos vêm só do fold de treino.

Efeito total de uma característica (efeito direto + transbordamento) na forma
simples: β / (1 − ρ).
"""
import numpy as np
import pandas as pd

from avm import config, espacial
from avm.modelos.linear import ConstrutorMatriz


class ModeloSAR:
    def __init__(self, tipologia, correcao=None, variante_w="knn", k=config.K_VIZINHOS_SAR):
        self.tipologia = tipologia
        self.correcao = correcao
        self.variante_w = variante_w
        self.k = k
        self.construtor = ConstrutorMatriz(config.VARIAVEIS_NUMERICAS[tipologia],
                                           config.VARIAVEIS_CATEGORICAS[tipologia],
                                           com_constante=False)

    @property
    def nome(self):
        return "sar" if self.variante_w == "knn" else "sar_outros_predios"

    @property
    def excluir_mesmo_predio(self):
        return self.variante_w == "knn_outros_predios"

    def _alvo(self, df):
        y = df["y"].to_numpy()
        if self.correcao is not None:
            y = self.correcao.para_data_base(y, df["t"])
        return y

    def fit(self, df):
        import spreg                          # só no ajuste: a previsão não usa o spreg

        self.construtor.ajustar(df)
        X = self.construtor.transformar(df)
        y = self._alvo(df)
        w = espacial.w_knn(df, self.k, self.excluir_mesmo_predio)
        modelo = spreg.GM_Lag(y.reshape(-1, 1), X.to_numpy(), w=w, w_lags=1,
                              spat_diag=False, spat_impacts=None,
                              name_y="y", name_x=list(X.columns))
        self.estimador_ = "2SLS"
        self.rho_2sls_ = float(modelo.betas[-1, 0])
        if not -1 < self.rho_2sls_ < 1:
            # ρ inadmissível: reestima por máxima verossimilhança
            modelo = spreg.ML_Lag(y.reshape(-1, 1), X.to_numpy(), w=w, method="LU",
                                  spat_impacts=None, name_y="y", name_x=list(X.columns))
            self.estimador_ = "ML"
        coef = modelo.betas.ravel()
        self.constante_ = float(coef[0])
        self.beta_ = pd.Series(coef[1:-1], index=X.columns)
        self.rho_ = float(coef[-1])
        self.erro_padrao_ = pd.Series(np.sqrt(np.diag(modelo.vm)),
                                      index=["CONSTANTE", *X.columns, "rho"])
        self.coeficientes_ = pd.Series(coef, index=["CONSTANTE", *X.columns, "rho"])
        self.residuos_ = modelo.u.ravel()          # y − Xβ − ρWy (no treino)
        self.medias_X_ = X.mean()                  # x̄ (para o SHAP exato)
        self.media_wy_ = float((w.sparse @ y).mean())   # média de Wy no treino
        self.pseudo_r2_ = float(modelo.pr2)
        self.n_ = len(df)
        # o que é preciso guardar para prever fora da amostra
        self.xy_treino_ = espacial.coordenadas_com_jitter(df)
        self.y_treino_ = y
        self.predio_treino_ = df["building_group"].to_numpy()
        self.w_ = w                                # só em memória (ver __getstate__)
        return self

    def __getstate__(self):
        estado = self.__dict__.copy()
        estado.pop("w_", None)
        return estado

    def media_vizinhos(self, df):
        """Wy para imóveis novos: média do y (data-base) dos k vizinhos do treino."""
        xy = df[["x_utm", "y_utm"]].to_numpy(dtype=float)
        grupos_t = self.predio_treino_ if self.excluir_mesmo_predio else None
        grupos_q = df["building_group"].to_numpy() if self.excluir_mesmo_predio else None
        idx = espacial.vizinhos(self.xy_treino_, xy, self.k, grupos_t, grupos_q)
        return self.y_treino_[idx].mean(axis=1)

    def predict(self, df):
        """ln(R$/m²) previsto na data da transação de cada linha (fora da amostra)."""
        X = self.construtor.transformar(df).to_numpy()
        pred = self.constante_ + X @ self.beta_.to_numpy() + self.rho_ * self.media_vizinhos(df)
        if self.correcao is not None:
            pred = self.correcao.da_data_base(pred, df["t"])
        return pred

    def efeitos_totais(self):
        """β, efeito total β/(1−ρ) e ambos em %."""
        tab = pd.DataFrame({"beta": self.beta_, "efeito_total": self.beta_ / (1 - self.rho_)})
        tab["beta_pct"] = 100 * (np.exp(tab["beta"]) - 1)
        tab["efeito_total_pct"] = 100 * (np.exp(tab["efeito_total"]) - 1)
        return tab


def comparar_ml_2sls(df, tipologia, correcao, n_amostra=config.TAMANHO_AMOSTRA_ML_LAG):
    """Didático: estima ρ por máxima verossimilhança (ML_Lag) numa subamostra
    e compara com o 2SLS na MESMA subamostra."""
    import spreg

    amostra = df.sample(n=min(n_amostra, len(df)), random_state=config.SEED)
    construtor = ConstrutorMatriz(config.VARIAVEIS_NUMERICAS[tipologia],
                                  config.VARIAVEIS_CATEGORICAS[tipologia], com_constante=False)
    X = construtor.ajustar(amostra).transformar(amostra).to_numpy()
    y = correcao.para_data_base(amostra["y"].to_numpy(), amostra["t"]).reshape(-1, 1)
    w = espacial.w_knn(amostra)
    ml = spreg.ML_Lag(y, X, w=w, method="LU", spat_impacts=None)
    gm = spreg.GM_Lag(y, X, w=w, spat_diag=False, spat_impacts=None)
    return {"n": len(amostra), "rho_ML": float(ml.rho), "rho_2SLS": float(gm.betas[-1, 0])}
