"""
Avaliação por COMPARÁVEIS (k vizinhos mais parecidos) — o método
comparativo direto, feito de forma transparente.

Distância ponderada entre o avaliando e cada venda da mesma tipologia:

    d² = w_loc·(dist_m / s_loc)² + w_area·(Δln área / s_area)²
       + w_pad·(Δpadrão / s_pad)² + w_idade·(Δidade / s_idade)²
       [+ w_ter·(Δln terreno / s_ter)²  — casas]

s_loc é escolhido pelo usuário (padrão 1.000 m); as demais escalas são o
desvio-padrão da variável na tipologia. Pesos w de 0 a 5.

Depois: (1) R$/m² de cada comparável, opcionalmente levado à data da
avaliação pelo índice temporal e homogeneizado pelos coeficientes do modelo
linear; (2) saneamento (±30% da mediana ou critério de Chauvenet);
(3) estimativa = mediana ou média ponderada por 1/d; (4) IC 80% pela t de
Student, x̄ ± t(0,10; n−1)·s/√n; (5) campo de arbítrio ±15%.
"""
import numpy as np
import pandas as pd
from scipy import stats

PESOS_PADRAO = {"loc": 3.0, "area": 2.0, "padrao": 2.0, "idade": 1.0, "terreno": 1.0}


def _escalas(base):
    def dp(serie):
        v = float(np.nanstd(serie))
        return v if v > 0 else 1.0
    return {"area": dp(base["ln_area"]), "padrao": dp(base["finish_grade"]),
            "idade": dp(base["idade"]), "terreno": dp(base["ln_terreno"])}


def distancias(base, imovel, pesos, s_loc=1000.0):
    """Distância em metros e distância ponderada d de cada venda ao avaliando."""
    a = imovel.iloc[0]
    esc = _escalas(base)
    dist_m = np.hypot(base["x_utm"] - a["x_utm"], base["y_utm"] - a["y_utm"])
    d2 = (pesos.get("loc", 0) * (dist_m / s_loc) ** 2
          + pesos.get("area", 0) * ((base["ln_area"] - a["ln_area"]) / esc["area"]) ** 2
          + pesos.get("padrao", 0) * ((base["finish_grade"] - a["finish_grade"]) / esc["padrao"]) ** 2
          + pesos.get("idade", 0) * ((base["idade"] - a["idade"]) / esc["idade"]) ** 2)
    if a["property_type"] == "house":
        d2 = d2 + pesos.get("terreno", 0) * ((base["ln_terreno"] - a["ln_terreno"]) / esc["terreno"]) ** 2
    return dist_m, np.sqrt(d2)


def homogeneizar(comparaveis, imovel, modelo_linear):
    """ln(R$/m²) do comparável ajustado para as características do avaliando,
    pelos coeficientes do linear B (sem localização e sem tempo):
        ln vu_ajustado = ln vu + Σ β_j (x_avaliando,j − x_comparável,j)."""
    cons = modelo_linear.construtor
    Xc = cons.transformar(comparaveis)
    Xa = cons.transformar(imovel).iloc[0]
    colunas = [c for c in Xc.columns if c not in ("const", "t") and not c.startswith("setor[")]
    beta = modelo_linear.coeficientes_[colunas]
    return ((Xa[colunas] - Xc[colunas]) * beta).sum(axis=1)


def sanear(valores, regra):
    """Máscara booleana dos valores mantidos."""
    v = np.asarray(valores, dtype=float)
    if regra == "30% da mediana":
        med = np.median(v)
        return (v >= 0.7 * med) & (v <= 1.3 * med)
    if regra == "Chauvenet":
        n = len(v)
        if n < 3 or np.std(v, ddof=1) == 0:
            return np.ones(n, bool)
        z = np.abs(v - v.mean()) / np.std(v, ddof=1)
        prob_bilateral = 2 * stats.norm.sf(z)
        return n * prob_bilateral >= 0.5
    return np.ones(len(v), bool)


def avaliar_por_comparaveis(base, imovel, pesos=PESOS_PADRAO, k=15, s_loc=1000.0, raio_max_m=None,
                            meses=None, mesmo_padrao=False, incluir_mesmo_predio=True,
                            correcao=None, modelo_linear=None, homogeneizacao=False,
                            regra_saneamento="30% da mediana", estimador="mediana", nivel=0.80,
                            arbitrio=0.15):
    """Seleciona os k comparáveis e calcula a estimativa. Devolve um dicionário."""
    a = imovel.iloc[0]
    b = base[base["property_type"] == a["property_type"]].copy()
    if meses is not None:
        b = b[(b["month_index"] >= meses[0]) & (b["month_index"] <= meses[1])]
    if mesmo_padrao:
        b = b[b["iptu_standard_code"] == a["iptu_standard_code"]]
    if not incluir_mesmo_predio:
        b = b[b["building_group"] != a["building_group"]]
    b["dist_m"], b["d"] = distancias(b, imovel, pesos, s_loc)
    if raio_max_m:
        b = b[b["dist_m"] <= raio_max_m]
    if b.empty:
        return {"ok": False, "mensagem": "Nenhuma venda atende aos filtros."}
    comp = b.nsmallest(k, "d").copy()

    comp["vu"] = comp["declared_price_brl"] / comp["reference_area_m2"]
    ln_vu = np.log(comp["vu"])
    if correcao is not None:   # leva à data da avaliação pelo índice temporal
        ln_vu = ln_vu + correcao.taxa_mensal * (a["t"] - comp["t"])
    if homogeneizacao and modelo_linear is not None:
        ln_vu = ln_vu + homogeneizar(comp, imovel, modelo_linear)
    comp["vu_ajustado"] = np.exp(ln_vu)
    comp["usado"] = sanear(comp["vu_ajustado"], regra_saneamento)
    comp["peso"] = np.where(comp["usado"], 1.0 / (comp["d"] + 0.05), 0.0)
    comp["peso"] = comp["peso"] / comp["peso"].sum() if comp["peso"].sum() > 0 else 0.0

    usados = comp.loc[comp["usado"], "vu_ajustado"].to_numpy()
    n = len(usados)
    media = float(np.mean(usados))
    dp = float(np.std(usados, ddof=1)) if n > 1 else np.nan
    if estimador == "mediana":
        estimativa = float(np.median(usados))
    else:
        estimativa = float(np.sum(comp.loc[comp["usado"], "peso"] * usados))
    t_crit = stats.t.ppf(0.5 + nivel / 2, n - 1) if n > 1 else np.nan
    margem = t_crit * dp / np.sqrt(n) if n > 1 else np.nan
    return {
        "ok": True, "comparaveis": comp, "n_selecionados": len(comp), "n_usados": n,
        "estimativa_vu": estimativa, "media_vu": media, "desvio_vu": dp,
        "cv_%": 100 * dp / media if n > 1 else np.nan,
        "ic_inf": media - margem, "ic_sup": media + margem, "t_critico": t_crit,
        "arbitrio_inf": estimativa * (1 - arbitrio), "arbitrio_sup": estimativa * (1 + arbitrio),
        "area": float(a["reference_area_m2"]),
    }
