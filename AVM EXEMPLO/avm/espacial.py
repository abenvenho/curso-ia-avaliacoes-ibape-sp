"""
Ferramentas espaciais: vizinhos, matriz de pesos W, I de Moran e LISA.

Vizinhos de distância zero: todas as vendas de um mesmo prédio têm a mesma
coordenada. Para que a escolha dos "10 mais próximos" entre vários empatados
não dependa da ordem das linhas, aplicamos um pequeno deslocamento aleatório
(jitter) de até 1 m, com semente fixa. Isso NÃO resolve o fato de que os
vizinhos podem ser do mesmo prédio — para isso há a opção de excluir o
próprio prédio (variante "knn_outros_predios").
"""
import numpy as np
from scipy import sparse
from sklearn.neighbors import NearestNeighbors

from avm import config


def coordenadas_com_jitter(df, maximo_m=config.JITTER_MAXIMO_M, semente=config.SEED):
    """Coordenadas UTM com deslocamento uniforme em [-maximo, +maximo] metros."""
    rng = np.random.default_rng(semente)
    xy = df[["x_utm", "y_utm"]].to_numpy(dtype=float)
    return xy + rng.uniform(-maximo_m, maximo_m, size=xy.shape)


def vizinhos(xy_referencia, xy_consulta, k, grupos_referencia=None, grupos_consulta=None,
             mesmo_conjunto=False):
    """Índices dos k vizinhos mais próximos (no conjunto de referência) de cada
    ponto de consulta.

    mesmo_conjunto=True: consulta = referência; o próprio ponto é excluído.
    grupos_*: se informados, exclui vizinhos do MESMO grupo (ex.: prédio)."""
    nn = NearestNeighbors().fit(xy_referencia)
    n_ref = len(xy_referencia)

    if grupos_referencia is None:
        extra = 1 if mesmo_conjunto else 0
        _, idx = nn.kneighbors(xy_consulta, n_neighbors=k + extra)
        if not mesmo_conjunto:
            return idx
        proprio = np.arange(len(xy_consulta))[:, None]
        # remove o próprio ponto (normalmente o 1º); se não aparecer, a última coluna
        e_proprio = idx == proprio
        sem_proprio = np.where(e_proprio.any(1, keepdims=True), ~e_proprio,
                               np.arange(k + 1)[None, :] < k)
        return idx[sem_proprio].reshape(len(idx), k)

    grupos_referencia = np.asarray(grupos_referencia)
    grupos_consulta = np.asarray(grupos_consulta)
    resultado = np.empty((len(xy_consulta), k), dtype=int)
    pendentes = np.arange(len(xy_consulta))
    m = k + 30
    while len(pendentes):
        m_ef = min(m, n_ref)
        _, idx = nn.kneighbors(xy_consulta[pendentes], n_neighbors=m_ef)
        valido = grupos_referencia[idx] != grupos_consulta[pendentes][:, None]
        suficiente = (valido.sum(1) >= k) | (m_ef == n_ref)
        ordem = np.argsort(~valido, axis=1, kind="stable")[:, :k]
        escolhidos = np.take_along_axis(idx, ordem, axis=1)
        resultado[pendentes[suficiente]] = escolhidos[suficiente]
        pendentes = pendentes[~suficiente]
        m *= 4
    return resultado


def matriz_w(indices_vizinhos):
    """Matriz W padronizada na linha (cada vizinho pesa 1/k) como objeto libpysal."""
    from libpysal.weights import WSP      # só ao montar W (ajuste e diagnósticos)

    n, k = indices_vizinhos.shape
    linhas = np.repeat(np.arange(n), k)
    W = sparse.csr_matrix((np.full(n * k, 1.0 / k), (linhas, indices_vizinhos.ravel())),
                          shape=(n, n))
    w = WSP(W).to_W(silence_warnings=True)
    w.transform = "r"
    return w


def w_knn(df, k=config.K_VIZINHOS_SAR, excluir_mesmo_predio=False):
    """W KNN (k vizinhos) para as linhas de `df`, com jitter."""
    xy = coordenadas_com_jitter(df)
    grupos = df["building_group"].to_numpy() if excluir_mesmo_predio else None
    idx = vizinhos(xy, xy, k, grupos, grupos, mesmo_conjunto=True)
    return matriz_w(idx)


def moran(valores, w, permutacoes=99):
    """I de Moran global (com p-valor por permutação e pela normal)."""
    from esda.moran import Moran
    m = Moran(np.asarray(valores, dtype=float), w, permutations=permutacoes)
    return {"I": float(m.I), "esperado": float(m.EI), "z": float(m.z_norm),
            "p_normal": float(m.p_norm), "p_permutacao": float(m.p_sim)}


def lisa(valores, w, permutacoes=99, alfa=0.05):
    """LISA (I de Moran local). Devolve o quadrante de cada ponto:
    'alto-alto', 'baixo-baixo', 'alto-baixo', 'baixo-alto' ou 'não significativo'."""
    from esda.moran import Moran_Local
    m = Moran_Local(np.asarray(valores, dtype=float), w, permutations=permutacoes,
                    seed=config.SEED, n_jobs=1)
    nomes = {1: "alto-alto", 2: "baixo-alto", 3: "baixo-baixo", 4: "alto-baixo"}
    quadrante = np.array([nomes[q] for q in m.q], dtype=object)
    quadrante[m.p_sim > alfa] = "não significativo"
    return quadrante
