"""Página 10 — GeoSampa: camadas urbanísticas e o teste de ganho preditivo."""
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

import comum
from avm import config, geosampa, mapas

comum.verificar_artefatos()
st.title("GeoSampa — camadas urbanísticas")
av = comum.avaliando()
loc = av["local"]

st.subheader("Explorar as camadas")
escolhidas = st.multiselect("Camadas (WMS do GeoSampa, exigem internet)", list(geosampa.CAMADAS_WMS),
                            default=["Zoneamento 2024"])
m = mapas.mapa_base(loc["lat"], loc["lon"], zoom=15)
mapas.adicionar_avaliando(m, loc["lat"], loc["lon"])
mapas.adicionar_wms(m, mostrar=escolhidas)
st_folium(mapas.finalizar(m), height=480, use_container_width=True, returned_objects=[], key="p10_mapa")
st.caption("O marcador é o imóvel em avaliação (páginas 7 e 8). Lotes só aparecem com zoom alto.")

st.subheader("Ficha urbanística do avaliando")
ficha = comum.ficha_urbanistica(loc["x_utm"], loc["y_utm"])
if ficha:
    st.table(pd.DataFrame({"item": list(ficha), "informação": list(ficha.values())}).set_index("item"))
else:
    st.info("As camadas do GeoSampa ainda não foram baixadas (rode o script 04).")

st.subheader("As camadas melhoram a previsão?")
caminho = config.PASTA_RELATORIOS / "geosampa_ganho.csv"
if not caminho.exists():
    st.info("O teste ainda não foi rodado (script 04).")
else:
    g = pd.read_csv(caminho)
    g = g[g["variante"] != "base"]
    g["tipologia"] = g["tipologia"].map(config.NOME_TIPOLOGIA)
    g["modelo"] = g["modelo"].map({"linear_B": "Linear B", "catboost": "CatBoost"})
    fig = px.bar(g, x="dif_media_folds_pp", y="variante", color="modelo", barmode="group",
                 facet_col="tipologia", orientation="h",
                 labels={"dif_media_folds_pp": "Δ MdAPE na grade de 1 km (p.p.; < 0 = ganho)",
                         "variante": "bloco acrescentado", "tipologia": ""})
    fig.add_vline(x=0, line_color="black")
    fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
    fig.update_layout(height=430, margin=dict(t=30, b=10))
    st.plotly_chart(fig, use_container_width=True)
    tab = g[["tipologia", "modelo", "variante", "dif_media_folds_pp", "folds_com_ganho", "dif_2026_pp", "agrega"]]
    tab.columns = ["tipologia", "modelo", "bloco", "Δ grade (p.p.)", "folds com ganho (de 5)", "Δ 2026 (p.p.)", "agrega?"]
    tab["agrega?"] = tab["agrega?"].map({True: "sim", False: "não"})
    st.dataframe(tab.round(2), hide_index=True, use_container_width=True)
    st.caption("Critério fixado antes do teste: o bloco agrega se reduzir o MdAPE em pelo menos 4 dos 5 "
               "folds da grade de 1 km **e** no teste 2026. Relatório completo: `relatorios/geosampa.md`.")


@st.cache_data
def vendas_com_atributos():
    attrs = pd.read_parquet(config.PASTA_CACHE / "geosampa_atributos.parquet")
    colunas = ["property_type", "x_utm", "y_utm", "declared_price_brl", "reference_area_m2"]
    v = comum.dados_todos()[colunas].merge(attrs[["x_utm", "y_utm", "zona_familia", "macroarea"]],
                                          on=["x_utm", "y_utm"], how="left")
    v["vu"] = v["declared_price_brl"] / v["reference_area_m2"]
    return v


if (config.PASTA_CACHE / "geosampa_atributos.parquet").exists():
    st.subheader("R$/m² mediano por família de zona e por macroárea")
    tip = comum.seletor_tipologia("p10_tip")
    v = vendas_com_atributos()
    v = v[v.property_type == tip]
    c1, c2 = st.columns(2)
    for col, campo, titulo in [(c1, "zona_familia", "Família de zona"), (c2, "macroarea", "Macroárea")]:
        t = v.groupby(campo)["vu"].agg(["size", "median"]).reset_index()
        t = t[t["size"] >= 30].sort_values("median")
        fig = px.bar(t, x="median", y=campo, orientation="h", hover_data={"size": True},
                     labels={"median": "R$/m² mediano", campo: titulo, "size": "vendas"})
        fig.update_layout(height=420, margin=dict(t=10, b=10))
        col.plotly_chart(fig, use_container_width=True)
    comum.aviso_area_iptu()

comum.conceito("""
**O que é o GeoSampa.** O portal de dados geográficos da Prefeitura de São Paulo. Aqui usamos o
**WFS** (dados vetoriais, baixados e guardados em cache pelo script 04) e o **WMS** (imagens prontas
para ligar no mapa). Coordenadas em SIRGAS 2000 / UTM 23S (EPSG:31983), as mesmas das guias de ITBI.

**Zoneamento vigente.** Usamos a Lei 18.081/2024 (revisão do zoneamento), e não o mapa de 2016.

**Teste de hipótese.** Uma camada pode diferenciar muito os preços (as barras de zona e macroárea
mostram isso) e ainda assim **não melhorar a previsão**: se o modelo já conhece a localização pelas
coordenadas e pelo setor fiscal, a zona apenas repete essa informação. O teste mede o ganho **fora
da amostra**, na grade de 1 km e no teste 2026, com um critério fixado antes de olhar o resultado.

**Cadastro de lotes.** O `lote_cidadao` tem 1,7 milhão de lotes; não é baixado inteiro. A busca por
SQL (páginas 7 e 8) consulta o lote ao vivo quando o SQL não está nas vendas.
""")
