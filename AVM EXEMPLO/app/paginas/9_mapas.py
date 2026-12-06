"""Página 9 — Mapas de valor: observado, planta genérica do modelo e resíduos."""
import numpy as np
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

import comum
from avm import config, mapas

comum.verificar_artefatos()
st.title("Mapas de valor")
tip = comum.seletor_tipologia("mapas_tip")
opcoes = {
    "Observado — hexágonos": ("observado_h3", "vu_mediana"),
    "Observado — setores fiscais": ("setores", f"obs_vu_{tip}"),
    "Modelo: planta genérica — hexágonos": ("modelo_h3", "vu_modelo"),
    "Modelo: planta genérica — setores fiscais": ("setores", f"pgv_vu_{tip}"),
    "Resíduos do ensemble — hexágonos": ("residuo_h3", "residuo"),
    "Resíduos do ensemble — setores fiscais": ("setores", f"res_{tip}"),
}
escolha = st.radio("Mapa", list(opcoes), horizontal=False)
arquivo, coluna = opcoes[escolha]
gdf = comum.mapa_geojson(arquivo if arquivo == "setores" else f"{arquivo}_{tip}")
if gdf is None:
    st.error("Os mapas ainda não foram gerados. Rode o script 05 (veja o README).")
    st.stop()

gdf = gdf[["geometry", coluna] + (["n"] if "n" in gdf.columns else [])
          + (["setor"] if "setor" in gdf.columns else [])].copy()
gdf = gdf[gdf[coluna].notna()]
residuo = coluna.startswith(("residuo", "res_"))
if residuo:
    gdf["texto"] = gdf[coluna].map(lambda v: f"{'+' if v >= 0 else ''}{comum.num(100 * v, 1)}%")
    escala = mapas.escala_cores(gdf[coluna], divergente=True,
                                legenda="previsto ÷ preço − 1 (azul: modelo subavalia; vermelho: superavalia)")
else:
    gdf["texto"] = gdf[coluna].map(lambda v: comum.reais(v) + "/m²")
    escala = mapas.escala_cores(gdf[coluna], legenda="R$/m² (área construída do IPTU)")
campos = {"texto": "valor"}
if "setor" in gdf.columns:
    campos["setor"] = "setor fiscal"
if "n" in gdf.columns and not arquivo.startswith("modelo"):
    gdf["n_txt"] = gdf["n"].astype(int).astype(str)
    campos["n_txt"] = "vendas"

m = mapas.mapa_base(zoom=11)
mapas.adicionar_coropletico(m, gdf, coluna, escala, campos, escolha)
mapas.adicionar_wms(m)
st_folium(mapas.finalizar(m), height=600, use_container_width=True, returned_objects=[], key="p9_mapa")

c1, c2, c3 = st.columns(3)
c1.metric("Áreas no mapa", comum.num(len(gdf), 0))
if residuo:
    c2.metric("Mediana do resíduo", f"{comum.num(100 * gdf[coluna].median(), 1)}%")
else:
    c2.metric("Mediana", comum.reais(gdf[coluna].median()) + "/m²")
    c3.metric("Faixa (p5 – p95)", f"{comum.reais(gdf[coluna].quantile(.05))} – {comum.reais(gdf[coluna].quantile(.95))}")
comum.aviso_area_iptu()
if arquivo.startswith("modelo") or coluna.startswith("pgv"):
    st.caption(comum.md(f"Paradigma: **{config.DESCRICAO_PARADIGMA[tip]}**, avaliado pelo ensemble no centro "
                        f"de cada quadra fiscal, na data-base dez/2025. Quadras sem nenhuma venda da tipologia "
                        f"a até {config.DIST_MAX_EXTRAPOLACAO_M} m ficam de fora (seria extrapolação)."))
    with st.expander("Planta genérica quadra a quadra (figura)"):
        st.image(str(config.PASTA_RELATORIOS / "figuras" / f"pgv_{tip}.png"))

comum.conceito("""
**Observado.** Mediana do R$/m² das vendas de 2025 e 2026 em cada hexágono H3 (resolução 8,
≈ 0,74 km²; só hexágonos com 10 ou mais vendas) ou em cada setor fiscal. Mistura imóveis
diferentes: um hexágono "caro" pode ser só um hexágono de imóveis novos e de alto padrão.

**Planta genérica do modelo.** O mesmo imóvel paradigma avaliado em todas as quadras: o que muda de
uma quadra para outra é **só a localização**. É a "planta genérica de valores" que o modelo
aprendeu, comparável à PGV da Prefeitura em espírito (não em método). Onde não há vendas por perto,
o modelo não é desenhado: árvores e SAR não sabem extrapolar para longe dos dados.

**Resíduos.** Mediana de (previsto ÷ preço − 1) das previsões **fora do fold**. Manchas vermelhas
(o modelo superavalia) ou azuis (subavalia) indicam que falta alguma informação local ao modelo,
e são candidatas a novas variáveis, como as camadas do GeoSampa (página 10).
""")
