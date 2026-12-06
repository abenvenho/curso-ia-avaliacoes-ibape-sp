"""Página 7 — Avaliar imóvel: valor, intervalos, SHAP, mapa e KML."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

import comum
from avm import avaliacao, exportar, mapas
from avm.dados import rotulo_mes

comum.verificar_artefatos()
st.title("Avaliar imóvel")
av = comum.avaliando()

tip = comum.seletor_tipologia_avaliando("p7")
st.subheader("1. Localização")
loc = comum.entrada_local("p7")
comum.mostrar_ficha(loc)
st.subheader("2. Características")
comum.aviso_area_iptu()
caract = comum.entrada_caracteristicas(tip, "p7")
mes = comum.entrada_data("p7")


@st.cache_data(show_spinner="Avaliando...")
def calcular(tipologia, local_itens, caract_itens, mes_index, building_group):
    conjunto, extras = comum.modelos(tipologia)
    imovel = avaliacao.montar_imovel(tipologia, dict(local_itens), dict(caract_itens), mes_index,
                                     building_group)
    res = avaliacao.avaliar(imovel, conjunto, extras)
    res["vizinhos"] = avaliacao.vizinhos_do_sar(conjunto, extras, imovel,
                                                comum.base_treino_tipologia(tipologia))
    res["sar_escolhido"] = extras["sar_escolhido"]
    return res


res = calcular(tip, tuple(sorted(loc.items())), tuple(sorted(caract.items())), mes, av["building_group"])

st.subheader("3. Resultado (ensemble)")
iv = res["intervalos"].set_index("tipo")
p80 = iv.iloc[0]
c1, c2, c3, c4 = st.columns(4)
c1.metric("Valor estimado", comum.reais(res["valor"]))
c2.metric("R$/m²", comum.reais(res["vu"]))
c3.metric("Intervalo de predição 80%", f"{comum.reais(p80['valor_inf'] / 1e3)} a "
          f"{comum.reais(p80['valor_sup'] / 1e3)} mil")
c4.metric("Grau de precisão (NBR, linear B)", res["grau_precisao"],
          help=f"Amplitude do IC 80% = {comum.num(100 * res['amplitude_ic80'], 1)}% da estimativa central.")
st.caption(f"Data de referência: {rotulo_mes(mes)}. O valor estima a **mediana** de mercado para um "
           "imóvel com estas características neste local (e^ŷ, sem a correção de Duan).")

tab = res["intervalos"].copy()
tab["R$/m²"] = tab.apply(lambda r: f"{comum.reais(r['vu_inf'])} a {comum.reais(r['vu_sup'])}", axis=1)
tab["R$ (total)"] = tab.apply(lambda r: f"{comum.reais(r['valor_inf'])} a {comum.reais(r['valor_sup'])}", axis=1)
st.dataframe(tab[["tipo", "R$/m²", "R$ (total)"]].rename(columns={"tipo": "intervalo"}),
             hide_index=True, use_container_width=True)
st.caption("O **IC da estimativa central** mostra a incerteza da *média* de imóveis iguais (é o da NBR); "
           "o **intervalo de predição** mostra onde deve cair o preço *deste* imóvel. O conformal 80% "
           "cobriu 82–85% das vendas de 2026 no teste.")

nomes = {"linear_A": "Linear A (sem localização)", "linear_B": "Linear B (setor fiscal)",
         "catboost": "CatBoost", "sar": "SAR (10 vizinhos)", "sar_outros_predios": "SAR (outros prédios)"}
mod = res["modelos"].copy()
mod["modelo"] = mod["modelo"].map(nomes)
mod["peso no ensemble"] = (100 * mod["peso"]).round(0).astype(int).astype(str) + "%"
mod["R$/m²"] = mod["vu"].map(comum.reais)
mod["valor"] = mod["valor"].map(comum.reais)
with st.expander("Estimativa de cada modelo"):
    st.dataframe(mod[["modelo", "peso no ensemble", "R$/m²", "valor"]], hide_index=True,
                 use_container_width=True)

st.subheader("4. Por que este valor? (SHAP)")
escala = st.radio("Escala", ["R$/m²", "ln(R$/m²)"], horizontal=True, key="p7_escala")
cas = res["cascata"]
if escala == "R$/m²":
    passos = cas["vu_acumulado"].diff().fillna(cas["vu_acumulado"])
    textos = ["base"] + [f"{'+' if v >= 0 else ''}{comum.num(v, 1)}%" for v in cas["variacao_%"].iloc[1:]]
    fig = go.Figure(go.Waterfall(
        x=list(cas["grupo"]) + ["Valor estimado"], y=list(passos) + [0],
        measure=["absolute"] + ["relative"] * (len(cas) - 1) + ["total"],
        text=textos + [comum.reais(res["vu"])], textposition="outside"))
    fig.update_layout(yaxis_title="R$/m²")
else:
    fig = go.Figure(go.Waterfall(
        x=list(cas["grupo"]) + ["Previsão (ln)"],
        y=[res["bases"]["ensemble"]] + list(cas["phi_ln"].iloc[1:]) + [0],
        measure=["absolute"] + ["relative"] * (len(cas) - 1) + ["total"],
        text=[comum.num(res["bases"]["ensemble"], 3)] + [comum.num(v, 3) for v in cas["phi_ln"].iloc[1:]]
        + [comum.num(res["y_ens"], 3)], textposition="outside"))
    fig.update_layout(yaxis_title="ln(R$/m²)")
fig.update_layout(height=430, margin=dict(t=20, b=10), showlegend=False)
st.plotly_chart(fig, use_container_width=True)
with st.expander("Contribuições por modelo (ln)"):
    st.dataframe(res["shap"].rename(columns=nomes | {"ensemble": "Ensemble"}).round(4), use_container_width=True)
    erro = max(abs(v) for v in res["conferencia_shap"].values())
    st.caption(f"Conferência da aditividade (base + Σφ − previsão): maior diferença = {erro:.1e}.")

st.subheader("5. Mapa: o avaliando e os vizinhos usados pelo SAR")
viz = res["vizinhos"]
m = mapas.mapa_base(loc["lat"], loc["lon"], zoom=16)
mapas.adicionar_avaliando(m, loc["lat"], loc["lon"],
                          [f"Valor: {comum.reais(res['valor'])}", f"R$/m²: {comum.reais(res['vu'])}"])
pontos = []
for _, v in viz.iterrows():
    vu = v["declared_price_brl"] / v["reference_area_m2"]
    pontos.append({"lat": v["lat"], "lon": v["lon"], "titulo": f"{v['street_name']}, {v['street_number']}",
                   "linhas": [f"R$/m²: {comum.reais(vu)}", f"Área: {comum.num(v['reference_area_m2'], 0)} m²",
                              f"Data: {v['transaction_date']:%d/%m/%Y}", f"Distância: {comum.num(v['dist_m'], 0)} m"]})
mapas.adicionar_numerados(m, pontos, nome_camada="Vizinhos do SAR (Wy)")
mapas.adicionar_wms(m)
st_folium(mapas.finalizar(m), height=420, use_container_width=True, returned_objects=[], key="p7_mapa_res")
st.markdown(f"[Abrir no Google Maps]({exportar.link_google_maps(loc['lat'], loc['lon'])}) · "
            f"[Abrir no Street View]({exportar.link_street_view(loc['lat'], loc['lon'])})")

tabela_viz = pd.DataFrame({
    "endereço": viz["street_name"] + ", " + viz["street_number"].astype(str),
    "área (m²)": viz["reference_area_m2"].round(0), "padrão": viz["iptu_standard_code"],
    "idade": viz["age_years"], "data": viz["transaction_date"].dt.strftime("%d/%m/%Y"),
    "R$/m²": (viz["declared_price_brl"] / viz["reference_area_m2"]).round(0),
    "distância (m)": viz["dist_m"].round(0)})
tabela_viz.index = range(1, len(tabela_viz) + 1)
st.dataframe(tabela_viz, use_container_width=True)

avaliando_kml = {"nome": "Avaliando", "lat": loc["lat"], "lon": loc["lon"],
                 "descricao": f"{comum.NOMES[tip]} · valor {comum.reais(res['valor'])} · "
                              f"R$/m² {comum.reais(res['vu'])} · IP80% {comum.reais(p80['valor_inf'])} a "
                              f"{comum.reais(p80['valor_sup'])}"}
pontos_kml = [{"nome": f"{i}. {p['titulo']}", "lat": p["lat"], "lon": p["lon"],
               "descricao": " · ".join(p["linhas"])} for i, p in enumerate(pontos, start=1)]
c1, c2 = st.columns(2)
c1.download_button("Baixar KML (Google Earth)", exportar.kml_pontos(avaliando_kml, pontos_kml),
                   file_name="avaliacao.kml", mime="application/vnd.google-earth.kml+xml")
c2.download_button("Baixar GeoJSON (QGIS)", exportar.geojson_pontos(avaliando_kml, pontos_kml),
                   file_name="avaliacao.geojson", mime="application/geo+json")

comum.conceito("""
**De onde vem o valor.** Os três modelos estimam ln(R$/m²) e o ensemble faz a média ponderada
(pesos da página 6). O valor em R$ é e^ŷ × área. Como ŷ é a média de um logaritmo, e^ŷ estima a
**mediana** condicional, a referência natural em avaliação.

**Intervalos.** O intervalo de **predição conformal** usa os erros que o ensemble cometeu fora da
amostra, separados por faixa de padrão (Mondrian). O linear B dá os intervalos clássicos: o IC da
estimativa central, que entra no grau de precisão da NBR, e o intervalo de predição pela t de
Student.

**SHAP.** Cada barra mostra quanto um grupo de características afastou o valor do imóvel médio da
tipologia. No linear é exato: β(x − x̄). No CatBoost vem das próprias árvores. No SAR, a
"localização" é ρ(Wy − média de Wy). A explicação do ensemble é a média ponderada das
explicações. Em R$, cada fator multiplica o anterior: a ordem das barras (dos maiores efeitos
para os menores) altera o tamanho em R$ de cada barra, mas não o resultado final.

**Vizinhos do SAR.** São as 10 vendas de 2025 cujo R$/m² médio forma o Wy deste imóvel.

**Camadas do GeoSampa.** No ícone de camadas do mapa é possível ligar zoneamento, macroáreas, eixos,
operações urbanas, risco geológico e lotes (imagens servidas pela Prefeitura; exigem internet).
A **ficha urbanística** usa as mesmas camadas, baixadas pelo script 04.
""")
