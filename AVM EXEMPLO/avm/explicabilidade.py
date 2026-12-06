"""
SHAP por estimativa: quanto cada característica empurrou o valor para cima
ou para baixo em relação a um "imóvel médio" (o valor-base).

Tudo em ln(R$/m²), onde os três modelos são ADITIVOS:
    ŷ = valor-base + Σ φ_j

  Linear:    φ_j = β_j · (x_j − x̄_j)                  (exato)
  CatBoost:  SHAP nativo das árvores (TreeSHAP), na data-base,
             + o termo da correção temporal g·(t − t_base)
  SAR:       φ_j = β_j · (x_j − x̄_j)  para as características
             φ_vizinhança = ρ · (Wy − média de Wy)    ("localização")
             + o termo da correção temporal
  Ensemble:  φ = Σ_m w_m · φ_m ;  valor-base = Σ_m w_m · base_m

Em R$: um φ em ln vira um FATOR multiplicativo e^φ, ou seja, uma variação
de (e^φ − 1) × 100 %. A cascata em R$ aplica os fatores em sequência.
"""
import numpy as np
import pandas as pd

GRUPO = {
    "ln_area": "Área", "idade": "Idade", "idade2": "Idade",
    "andar": "Andar", "andar_ausente": "Andar",
    "ln_terreno": "Terreno (fração ideal × lote)", "ln_testada": "Testada",
    "em_condominio": "Condomínio", "ln_dist_estacao": "Distância à estação",
    "t": "Data", "correcao_temporal": "Data",
    "x_utm": "Localização", "y_utm": "Localização", "x_rot45": "Localização",
    "y_rot45": "Localização", "setor": "Localização", "vizinhanca": "Localização",
    "padrao": "Padrão construtivo", "uso": "Uso",
}


def grupo_de(coluna):
    if coluna.startswith("setor["):
        return "Localização"
    if coluna.startswith("padrao["):
        return "Padrão construtivo"
    if coluna.startswith("uso["):
        return "Uso"
    return GRUPO.get(coluna, coluna)


def agrupar(phi):
    """Soma as contribuições por grupo (ex.: todas as dummies de setor = localização)."""
    return phi.groupby([grupo_de(c) for c in phi.index]).sum()


def _termo_tempo(modelo, imovel):
    if getattr(modelo, "correcao", None) is None:
        return 0.0
    c = modelo.correcao
    return float(c.taxa_mensal * (imovel["t"].iloc[0] - c.mes_base))


def shap_linear(modelo, imovel):
    X = modelo.construtor.transformar(imovel).iloc[0]
    beta = modelo.coeficientes_
    medias = modelo.medias_X_
    base = float((medias * beta).sum())
    phi = (beta * (X - medias)).drop("const")
    return base, phi


def shap_catboost(modelo, imovel):
    valores = modelo.shap(imovel)[0]
    phi = pd.Series(valores[:-1], index=modelo.variaveis)
    phi["correcao_temporal"] = _termo_tempo(modelo, imovel)
    return float(valores[-1]), phi


def shap_sar(modelo, imovel):
    X = modelo.construtor.transformar(imovel).iloc[0]
    beta, medias = modelo.beta_, modelo.medias_X_
    base = modelo.constante_ + float((medias * beta).sum()) + modelo.rho_ * modelo.media_wy_
    phi = beta * (X - medias)
    wy = float(modelo.media_vizinhos(imovel)[0])
    phi["vizinhanca"] = modelo.rho_ * (wy - modelo.media_wy_)
    phi["correcao_temporal"] = _termo_tempo(modelo, imovel)
    return base, phi


def shap_modelo(nome, modelo, imovel):
    if nome.startswith("linear"):
        return shap_linear(modelo, imovel)
    if nome.startswith("catboost"):
        return shap_catboost(modelo, imovel)
    return shap_sar(modelo, imovel)


def shap_ensemble(conjunto, pesos, imovel):
    """Tabela grupos × modelos (em ln) com a coluna do ensemble, mais os
    valores-base. Confere a aditividade: base + Σφ = previsão."""
    colunas, bases = {}, {}
    for nome in pesos.modelos:
        base, phi = shap_modelo(nome, conjunto.modelos_[nome], imovel)
        colunas[nome] = agrupar(phi)
        bases[nome] = base
    tabela = pd.DataFrame(colunas).fillna(0.0)
    w = pesos.pesos_[pesos.modelos]
    tabela["ensemble"] = tabela[pesos.modelos].to_numpy() @ w.to_numpy()
    bases["ensemble"] = float(sum(w[m] * bases[m] for m in pesos.modelos))
    previsto = conjunto.predict(imovel)[pesos.modelos].iloc[0]
    previsto["ensemble"] = float(previsto[pesos.modelos] @ w)
    conferencia = {m: float(bases[m] + tabela[m].sum() - previsto[m]) for m in bases}
    return tabela, pd.Series(bases), previsto, conferencia


def cascata_em_reais(base_ln, phi_ln, area):
    """Passos da cascata: começa no valor-base e aplica cada fator e^φ.
    Devolve DataFrame com grupo, φ (ln), variação %, R$/m² acumulado e
    contribuição em R$ (na ordem dos maiores efeitos)."""
    ordem = phi_ln.reindex(phi_ln.abs().sort_values(ascending=False).index)
    vu = np.exp(base_ln)
    linhas = [{"grupo": "Valor-base (imóvel médio)", "phi_ln": np.nan, "variacao_%": np.nan,
               "vu_acumulado": vu, "contribuicao_R$": vu * area}]
    for grupo, phi in ordem.items():
        novo = vu * np.exp(phi)
        linhas.append({"grupo": grupo, "phi_ln": phi, "variacao_%": 100 * (np.exp(phi) - 1),
                       "vu_acumulado": novo, "contribuicao_R$": (novo - vu) * area})
        vu = novo
    return pd.DataFrame(linhas)
