"""
ETAPA 4 — GeoSampa: baixar camadas, juntar às vendas e TESTAR o ganho preditivo.

  1. Baixa as camadas do GeoSampa (WFS) para cache/geosampa/*.gpkg
     (pula as que já estão em cache; use --atualizar para baixar de novo).
  2. Junção espacial: cada venda (2025 e 2026) recebe zona, macroárea, eixo,
     operação urbana, risco, densidade, vulnerabilidade, distância a parque...
     -> cache/geosampa_atributos.parquet
  3. Teste de hipótese: "a camada X melhora a previsão além do que o modelo já
     sabe pela localização (coordenadas e setor fiscal)?". Para cada bloco de
     camadas, CatBoost e linear B são reestimados COM o bloco e comparados ao
     modelo SEM ele, fora da amostra:
       - validação por grade de 1 km (os mesmos 5 folds), diferença fold a fold;
       - teste temporal 2025 -> 2026.
     Critério fixado ANTES de ver o resultado: o bloco "agrega" se reduzir o
     MdAPE em pelo menos 4 dos 5 folds E no teste 2026.
     -> relatorios/geosampa.md e relatorios/geosampa_ganho.csv

Como rodar (na pasta do projeto, depois das etapas 01 a 03):
    ~/.venvs/avm-ibape/bin/python scripts/04_baixar_geosampa.py
    ~/.venvs/avm-ibape/bin/python scripts/04_baixar_geosampa.py --atualizar
"""
import os
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from joblib import Parallel, delayed

from avm import config, geosampa, validacao
from avm.dados import CorrecaoTemporal
from avm.modelos.catboost_modelo import ModeloCatBoost
from avm.modelos.linear import ModeloLinear
from avm.relatorio import numero_br, tabela_md

# Blocos de camadas testados (hipóteses). Numéricas e categóricas.
BLOCOS = {
    "zoneamento": ([], ["zona"]),
    "macroárea": ([], ["macroarea"]),
    "eixo": (["em_eixo"], []),
    "operação urbana": ([], ["operacao_urbana"]),
    "risco": (["em_risco_geologico", "ln_dist_alagamento"], ["aptidao_geotecnica"]),
    "censo (densidade, vulnerabilidade)": (["ln_densidade", "ivs"], []),
    "parques": (["ln_dist_parque"], []),
}
BLOCOS["todas"] = (sorted({v for n, _ in BLOCOS.values() for v in n}),
                   sorted({v for _, c in BLOCOS.values() for v in c}))


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ---------------------------------------------------------------------------
# 1 e 2. Download e junção
# ---------------------------------------------------------------------------
def baixar(atualizar):
    for nome in geosampa.CAMADAS:
        if (geosampa.PASTA / f"{nome}.gpkg").exists() and not atualizar:
            log(f"  {nome}: em cache")
            continue
        log(f"  {nome}: baixando...")
        geosampa.baixar_camada(nome, log=lambda m: None)


def juntar():
    treino = pd.read_parquet(config.PASTA_CACHE / "dados_treino.parquet")
    teste = pd.read_parquet(config.PASTA_CACHE / "dados_teste.parquet")
    pontos = pd.concat([treino, teste])[["x_utm", "y_utm"]].drop_duplicates().reset_index(drop=True)
    camadas = {n: geosampa.carregar_camada(n) for n in geosampa.camadas_disponiveis()}
    attrs = geosampa.atributos_urbanisticos(pontos, camadas)
    attrs = pd.concat([pontos, attrs], axis=1)
    attrs.to_parquet(config.PASTA_CACHE / "geosampa_atributos.parquet")
    return attrs


def com_atributos(df, attrs):
    d = df.merge(attrs, on=["x_utm", "y_utm"], how="left")
    d["ln_dist_alagamento"] = np.log1p(d["dist_alagamento_m"])
    d["ln_dist_parque"] = np.log1p(d["dist_parque_m"])
    d["ln_densidade"] = np.log1p(d["densidade_hab_ha"])
    return d


# ---------------------------------------------------------------------------
# 3. Teste de ganho
# ---------------------------------------------------------------------------
def _ajustar_prever(tip, treino, teste, threads):
    """Ajusta, num processo, o modelo base e cada variante; devolve previsões."""
    warnings.filterwarnings("ignore")
    config.PARAMETROS_CATBOOST["thread_count"] = threads
    prev = {}
    base_linear = ModeloLinear(tip, com_localizacao=True).fit(treino)
    correcao = CorrecaoTemporal(base_linear.taxa_mensal)
    prev[("linear_B", "base")] = base_linear.predict(teste)
    prev[("catboost", "base")] = ModeloCatBoost(tip, correcao).fit(treino).predict(teste)
    for bloco, (num, cat) in BLOCOS.items():
        prev[("linear_B", bloco)] = ModeloLinear(tip, True, True, num, cat).fit(treino).predict(teste)
        prev[("catboost", bloco)] = ModeloCatBoost(tip, correcao, extras_numericas=num,
                                                   extras_categoricas=cat).fit(treino).predict(teste)
    return pd.DataFrame(prev, index=teste.index)


def testar_ganho(tip, treino, teste):
    folds = validacao.gerar_folds(treino, "grade_1km")
    n_proc = min(config.N_PROCESSOS, len(folds))
    threads = max(1, (os.cpu_count() or 2) // n_proc)
    partes = Parallel(n_jobs=n_proc)(delayed(_ajustar_prever)(tip, treino.iloc[a], treino.iloc[b], threads)
                                     for a, b in folds)
    linhas = []
    for (modelo, variante) in partes[0].columns:
        por_fold = []
        for (a, b), p in zip(folds, partes):
            df_b = treino.iloc[b]
            m_var = validacao.metricas_de_ln(df_b, p[(modelo, variante)])["MdAPE_%"]
            m_base = validacao.metricas_de_ln(df_b, p[(modelo, "base")])["MdAPE_%"]
            por_fold.append(m_var - m_base)
        oof = pd.concat([p[(modelo, variante)] for p in partes]).loc[treino.index]
        linhas.append({"tipologia": tip, "modelo": modelo, "variante": variante,
                       "MdAPE_grade_%": validacao.metricas_de_ln(treino, oof)["MdAPE_%"],
                       "dif_media_folds_pp": float(np.mean(por_fold)),
                       "dif_dp_folds_pp": float(np.std(por_fold, ddof=1)),
                       "folds_com_ganho": int(sum(d < 0 for d in por_fold))})
    # teste temporal 2025 -> 2026
    p26 = _ajustar_prever(tip, treino, teste, os.cpu_count() or 2)
    for linha in linhas:
        m = validacao.metricas_de_ln(teste, p26[(linha["modelo"], linha["variante"])])
        b = validacao.metricas_de_ln(teste, p26[(linha["modelo"], "base")])
        linha["MdAPE_2026_%"] = m["MdAPE_%"]
        linha["dif_2026_pp"] = m["MdAPE_%"] - b["MdAPE_%"]
        linha["agrega"] = (linha["variante"] != "base" and linha["folds_com_ganho"] >= 4
                           and linha["dif_2026_pp"] < 0)
    return pd.DataFrame(linhas)


# ---------------------------------------------------------------------------
# Relatório
# ---------------------------------------------------------------------------
def distribuicoes(treino):
    tabs = []
    for col, titulo in [("zona_familia", "Família de zona"), ("macroarea", "Macroárea"),
                        ("operacao_urbana", "Operação urbana")]:
        t = (treino.assign(vu=treino["declared_price_brl"] / treino["reference_area_m2"])
             .groupby(["property_type", col])["vu"].agg(["size", "median"]).reset_index())
        t = t[t["size"] >= 30]
        t["property_type"] = t["property_type"].map(config.NOME_TIPOLOGIA)
        t.columns = ["tipologia", titulo, "vendas", "R$/m² mediano"]
        tabs.append((titulo, t))
    return tabs


def escrever(resultados, treino, attrs):
    res = pd.concat(resultados, ignore_index=True)
    res.to_csv(config.PASTA_RELATORIOS / "geosampa_ganho.csv", index=False)
    blocos_tab = []
    for tip in config.TIPOLOGIAS:
        r = res[res.tipologia == tip].copy()
        r["modelo"] = r["modelo"].map({"linear_B": "Linear B", "catboost": "CatBoost"})
        r["agrega"] = r["agrega"].map({True: "**sim**", False: "não"})
        r = r[["modelo", "variante", "MdAPE_grade_%", "dif_media_folds_pp", "folds_com_ganho",
               "MdAPE_2026_%", "dif_2026_pp", "agrega"]]
        r.columns = ["modelo", "bloco acrescentado", "MdAPE grade (%)", "Δ médio por fold (p.p.)",
                     "folds com ganho (de 5)", "MdAPE 2026 (%)", "Δ 2026 (p.p.)", "agrega?"]
        blocos_tab.append(f"### {config.NOME_TIPOLOGIA[tip]}\n\n{tabela_md(r, casas=2)}\n")
    agregam = res[res.agrega & (res.variante != "todas")]
    if agregam.empty:
        conclusao = ("Nenhum bloco isolado passou no critério. A localização já está bem representada "
                     "pelas coordenadas e pelo setor fiscal: as camadas urbanísticas descrevem o lugar, "
                     "mas não acrescentam informação que o modelo ainda não tenha.")
    else:
        itens = "; ".join(f"{config.NOME_TIPOLOGIA[t]} / {'CatBoost' if m == 'catboost' else 'Linear B'}: "
                          f"{v} ({numero_br(d, 2)} p.p. na grade)"
                          for t, m, v, d in agregam[["tipologia", "modelo", "variante",
                                                     "dif_media_folds_pp"]].itertuples(index=False))
        conclusao = f"Blocos que passaram no critério: {itens}."
    # tamanho do efeito: o maior ganho entre os que passaram no critério
    # (se nenhum passou, entre todos os blocos)
    validas = res[res.agrega] if res.agrega.any() else res[res.variante != "base"]
    melhor = validas.loc[validas["dif_media_folds_pp"].idxmin()]
    base_mdape = res[(res.tipologia == melhor["tipologia"]) & (res.modelo == melhor["modelo"]) &
                     (res.variante == "base")]["MdAPE_grade_%"].iloc[0]
    cat_agrega = res[res.agrega & (res.modelo == "catboost")]
    conclusao += (
        f"\n\n**Tamanho do efeito.** Entre os que passaram no critério, o maior ganho médio foi de "
        f"{numero_br(-melhor['dif_media_folds_pp'], 2)} "
        f"ponto percentual de MdAPE ({config.NOME_TIPOLOGIA[melhor['tipologia']]}, "
        f"{'CatBoost' if melhor['modelo'] == 'catboost' else 'Linear B'}, bloco {melhor['variante']}), sobre um "
        f"MdAPE de {numero_br(base_mdape, 1)}%. O critério diz se o ganho é **consistente**, não se é "
        "**relevante**: ganhos de décimos de ponto não mudam o uso prático do modelo. "
        + ("No CatBoost, que tem a maior parte do peso do ensemble, " +
           (f"só {len(cat_agrega)} combinação(ões) de tipologia e bloco passaram no critério."
            if len(cat_agrega) else "nenhum bloco passou no critério.")))
    dist = "\n\n".join(f"**{t}** (treino 2025, grupos com 30 ou mais vendas)\n\n{tabela_md(tab, casas=0)}"
                       for t, tab in distribuicoes(treino))
    cobertura = 100 * attrs[["zona", "macroarea", "distrito"]].ne("sem zona").mean()
    camadas_txt = "\n".join(f"| {n} | `{i['camada']}` | {i['rotulo']} |" for n, i in geosampa.CAMADAS.items())
    texto = f"""# GeoSampa — camadas urbanísticas e teste de ganho preditivo

Gerado por `scripts/04_baixar_geosampa.py`. Semente = {config.SEED}. Camadas baixadas do WFS do
GeoSampa ({geosampa.URL_WFS}) e guardadas em `cache/geosampa/`.

## Camadas usadas

| nome | camada GeoSampa | descrição |
|---|---|---|
{camadas_txt}

**Zoneamento:** a camada `zoneamento_2016_map1`, citada no planejamento, é o zoneamento de **2016**
(Lei 16.402/2016) e **não** incorpora a revisão de 2024. Usamos `perimetro_zona_lei_18081_24`
(Lei 18.081/2024, "LPUOS vigente"), pois as vendas são de 2025–2026.

**Não baixadas:** `lote_cidadao` (1,7 milhão de lotes, consultado ao vivo só na busca por SQL do app)
e `mancha_inundacao_100` (647 mil polígonos). O risco de inundação foi representado pela distância
à ocorrência de alagamento registrada mais próxima.

Pontos de venda dentro de alguma zona: {numero_br(float(cobertura['zona']), 1)}%.

## Distribuição das vendas

{dist}

## Teste de hipótese: as camadas melhoram a previsão?

Pergunta: **além** do que o modelo já sabe pela localização (coordenadas e setor fiscal no CatBoost;
setor fiscal no linear B), a camada acrescenta informação útil para prever o preço de um imóvel que o
modelo não viu? Cada bloco é acrescentado **sozinho** ao modelo de base (e, por último, todos juntos).

Critério fixado antes de ver os resultados: o bloco **agrega** se reduzir o MdAPE em **pelo menos 4
dos 5 folds** da grade de 1 km **e** também no teste temporal 2026. Δ negativo = erro menor (ganho).

{''.join(blocos_tab)}
## Conclusão

{conclusao}

Leitura didática: uma variável pode ser "significativa" dentro da amostra e não melhorar a previsão
fora dela. Quando a localização já está no modelo, zoneamento e macroárea repetem, em grande parte,
o que as coordenadas e o setor fiscal já contam. Hipótese para outro teste (não feito aqui): num
modelo **sem** localização (linear A), as mesmas camadas deveriam ter efeito bem maior. Hipótese
testada e registrada, mesmo quando refutada.
"""
    (config.PASTA_RELATORIOS / "geosampa.md").write_text(texto, encoding="utf-8")


def main():
    atualizar = "--atualizar" in sys.argv
    log("1) Camadas do GeoSampa")
    baixar(atualizar)
    log("2) Junção espacial com as vendas")
    attrs = juntar()
    treino = com_atributos(pd.read_parquet(config.PASTA_CACHE / "dados_treino.parquet"), attrs)
    teste = com_atributos(pd.read_parquet(config.PASTA_CACHE / "dados_teste.parquet"), attrs)
    log("3) Teste de ganho preditivo")
    resultados = []
    for tip in config.TIPOLOGIAS:
        tr = treino[treino.property_type == tip].reset_index(drop=True)
        te = teste[teste.property_type == tip].reset_index(drop=True)
        log(f"  {config.NOME_TIPOLOGIA[tip]}...")
        resultados.append(testar_ganho(tip, tr, te))
    escrever(resultados, treino, attrs)
    res = pd.concat(resultados, ignore_index=True)
    print(res[["tipologia", "modelo", "variante", "dif_media_folds_pp", "folds_com_ganho",
               "dif_2026_pp", "agrega"]].round(2).to_string(index=False))
    log("Relatório: relatorios/geosampa.md")


if __name__ == "__main__":
    main()
