"""
Intervalos de predição do ensemble por PREDIÇÃO CONFORMAL (split conformal).

Ideia, em uma frase: olhamos os erros que o modelo cometeu FORA DO FOLD
(resíduos honestos) e usamos o quantil desses erros como margem.

    resíduo r = y − ŷ   (em ln)
    q = quantil de |r| de ordem ⌈(n+1)·nível⌉ / n
    intervalo = [ŷ − q ; ŷ + q]   em ln   ->  [e^(ŷ−q) ; e^(ŷ+q)] em R$/m²

A garantia ("cobre 80% das vezes") vale se os imóveis novos se parecem com
os do cálculo (troca­bilidade). Num mercado que mudou (2026), a garantia
pode falhar — por isso medimos a cobertura empírica no teste.

Três variantes:
  Global      — uma margem q para toda a tipologia.
  Mondrian    — uma margem por faixa de padrão (baixo, médio, alto, superior).
  Normalizado — margem proporcional à dispersão LOCAL dos resíduos
                (mediana de |r| dos 50 vizinhos mais próximos):
                intervalo = ŷ ± q·σ̂(x), com q quantil de |r|/σ̂.

Atenção: isto é um intervalo de PREDIÇÃO (onde deve cair o preço de UM
imóvel), não o intervalo de confiança da estimativa central da NBR.
"""
import numpy as np
import pandas as pd

from avm import config, espacial

MIN_POR_GRUPO = 200      # grupo Mondrian menor que isto usa a margem global
K_DISPERSAO = 50         # vizinhos para a dispersão local
SIGMA_MINIMO = 0.02      # piso da dispersão local (evita margem ~0)


def quantil_conformal(escores, nivel):
    """Quantil com correção de amostra finita: ordem ⌈(n+1)·nível⌉."""
    escores = np.sort(np.asarray(escores))
    n = len(escores)
    ordem = min(int(np.ceil((n + 1) * nivel)), n)
    return float(escores[ordem - 1])


class ConformalGlobal:
    nome = "global"

    def fit(self, residuos, nivel, **_):
        self.nivel = nivel
        self.q_ = quantil_conformal(np.abs(residuos), nivel)
        return self

    def intervalo(self, y_hat, **_):
        return y_hat - self.q_, y_hat + self.q_


class ConformalMondrian:
    nome = "mondrian_padrao"

    def fit(self, residuos, nivel, grupos, **_):
        self.nivel = nivel
        r = pd.Series(np.abs(residuos))
        g = pd.Series(np.asarray(grupos))
        self.q_global_ = quantil_conformal(r, nivel)
        self.q_ = {grupo: quantil_conformal(r[g == grupo], nivel)
                   for grupo in g.unique() if (g == grupo).sum() >= MIN_POR_GRUPO}
        return self

    def intervalo(self, y_hat, grupos, **_):
        q = pd.Series(np.asarray(grupos)).map(self.q_).fillna(self.q_global_).to_numpy()
        return y_hat - q, y_hat + q


class ConformalNormalizado:
    nome = "normalizado_local"

    def fit(self, residuos, nivel, df, **_):
        self.nivel = nivel
        self.xy_ = espacial.coordenadas_com_jitter(df)
        self.abs_r_ = np.abs(np.asarray(residuos))
        # dispersão local de cada ponto de calibração SEM usar o próprio resíduo
        idx = espacial.vizinhos(self.xy_, self.xy_, K_DISPERSAO, mesmo_conjunto=True)
        sigma = np.maximum(np.median(self.abs_r_[idx], axis=1), SIGMA_MINIMO)
        self.q_ = quantil_conformal(self.abs_r_ / sigma, nivel)
        return self

    def dispersao_local(self, df):
        xy = df[["x_utm", "y_utm"]].to_numpy(dtype=float)
        idx = espacial.vizinhos(self.xy_, xy, K_DISPERSAO)
        return np.maximum(np.median(self.abs_r_[idx], axis=1), SIGMA_MINIMO)

    def intervalo(self, y_hat, df, **_):
        margem = self.q_ * self.dispersao_local(df)
        return y_hat - margem, y_hat + margem


VARIANTES = [ConformalGlobal, ConformalMondrian, ConformalNormalizado]


def ajustar_conformais(residuos_oof, df_oof, niveis=config.NIVEIS_INTERVALO):
    """Ajusta as três variantes para cada nível. Devolve {(variante, nível): objeto}."""
    out = {}
    for classe in VARIANTES:
        for nivel in niveis:
            out[(classe.nome, nivel)] = classe().fit(
                residuos_oof, nivel, grupos=df_oof["faixa_padrao"].to_numpy(), df=df_oof)
    return out


def avaliar_cobertura(conformal, y, y_hat, df):
    """Cobertura empírica e amplitude média do intervalo (em % do valor central)."""
    inf, sup = conformal.intervalo(np.asarray(y_hat), grupos=df["faixa_padrao"].to_numpy(), df=df)
    y = np.asarray(y)
    cobertura = np.mean((y >= inf) & (y <= sup))
    amplitude = np.median((np.exp(sup) - np.exp(inf)) / np.exp(y_hat))
    return {"cobertura_%": 100 * cobertura, "amplitude_mediana_%": 100 * amplitude}
