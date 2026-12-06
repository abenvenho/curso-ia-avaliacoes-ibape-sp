"""Página 8 — Comparáveis (KNN): método comparativo com pesos e filtros ajustáveis."""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st
from streamlit_folium import st_folium

import comum
from avm import avaliacao, exportar, knn, mapas
from avm.dados import CorrecaoTemporal, rotulo_mes

comum.verificar_artefatos()
st.title("Comparáveis (k vizinhos mais parecidos)")
av = comum.avaliando()

tip = comum.seletor_tipologia_avaliando("p8")
with st.expander("Avaliando (o mesmo da página 7)", expanded=True):
    loc = comum.entrada_local("p8")
    caract = comum.entrada_caracteristicas(tip, "p8")
    mes = comum.entrada_data("p8")
comum.aviso_area_iptu()

st.subheader("Pesos da distância (0 = ignorar)")
c = st.columns(5 if tip == "house" else 4)
pesos = {"loc": c[0].slider("Localização", 0.0, 5.0, 3.0, 0.5),
         "area": c[1].slider("Área", 0.0, 5.0, 2.0, 0.5),
         "padrao": c[2].slider("Padrão", 0.0, 5.0, 2.0, 0.5),
         "idade": c[3].slider("Idade", 0.0, 5.0, 1.0, 0.5)}
if tip == "house":
    pesos["terreno"] = c[4].slider("Terreno", 0.0, 5.0, 1.0, 0.5)
if sum(pesos.values()) == 0:
    st.warning("Todos os pesos estão em zero; usei só a localização.")
    pesos["loc"] = 1.0

st.subheader("Seleção e tratamento")
c1, c2, c3 = st.columns(3)
k = c1.slider("k (número de comparáveis)", 5, 50, 15)
s_loc = c1.number_input("Escala da distância s_loc (m)", 100, 10000, 1000, 100)
raio = c1.number_input("Raio máximo (m; 0 = sem limite)", 0, 20000, 0, 250)
periodo = c2.select_slider("Período das vendas", options=list(range(-1, 20)), value=(-1, 19),
                           format_func=rotulo_mes)
mesmo_padrao = c2.checkbox("Só o mesmo padrão IPTU")
incluir_predio = c2.checkbox("Incluir vendas do mesmo prédio", value=True)
ajustar_data = c3.checkbox("Levar R$/m² à data da avaliação (índice temporal)", value=True)
homog = c3.checkbox("Homogeneizar pelos coeficientes do linear B")
saneamento = c3.radio("Saneamento", ["30% da mediana", "Chauvenet", "nenhum"], horizontal=True)
estimador = c3.radio("Estimativa", ["mediana", "média ponderada (1/d)"], horizontal=True)
mostrar_unidade = ("address_unit" in comum.dados("treino").columns and
                   st.checkbox("Mostrar o complemento (número da unidade) — dado pessoal, oculto por padrão"))

conjunto, extras = comum.modelos(tip)
imovel = avaliacao.montar_imovel(tip, loc, caract, mes, av["building_group"])
correcao = CorrecaoTemporal(conjunto.modelos_["linear_B"].taxa_mensal) if ajustar_data else None
r = knn.avaliar_por_comparaveis(
    comum.dados_todos(), imovel, pesos=pesos, k=k, s_loc=float(s_loc), raio_max_m=raio or None,
    meses=periodo, mesmo_padrao=mesmo_padrao, incluir_mesmo_predio=incluir_predio, correcao=correcao,
    modelo_linear=conjunto.modelos_["linear_B"], homogeneizacao=homog, regra_saneamento=saneamento,
    estimador="mediana" if estimador == "mediana" else "media_ponderada")

if not r["ok"]:
    st.error(r["mensagem"])
    st.stop()

area = r["area"]
st.subheader("Resultado")
m1, m2, m3, m4 = st.columns(4)
m1.metric("R$/m² estimado", comum.reais(r["estimativa_vu"]))
m2.metric("Valor estimado", comum.reais(r["estimativa_vu"] * area))
m3.metric("IC 80% (t de Student) — R$/m²", f"{comum.reais(r['ic_inf'])} a {comum.reais(r['ic_sup'])}")
m4.metric("Campo de arbítrio ±15% — R$", f"{comum.reais(r['arbitrio_inf'] * area / 1e3)} a "
          f"{comum.reais(r['arbitrio_sup'] * area / 1e3)} mil")
st.caption(comum.md(f"{r['n_usados']} de {r['n_selecionados']} comparáveis usados após o saneamento "
           f"({saneamento}). Média {comum.reais(r['media_vu'])}/m², desvio {comum.reais(r['desvio_vu'])}, "
           f"coeficiente de variação {comum.num(r['cv_%'], 1)}%. t crítico = {comum.num(r['t_critico'], 3)}."))


@st.cache_data(show_spinner=False)
def valor_avm(tipologia, local_itens, caract_itens, mes_index, building_group):
    conj, ext = comum.modelos(tipologia)
    im = avaliacao.montar_imovel(tipologia, dict(local_itens), dict(caract_itens), mes_index, building_group)
    return float(np.exp(ext["pesos"].predict(conj.predict(im))[0]))


vu_avm = valor_avm(tip, tuple(sorted(loc.items())), tuple(sorted(caract.items())), mes, av["building_group"])
st.info(comum.md(f"Para comparação, o AVM (ensemble, página 7) estima **{comum.reais(vu_avm)}/m²** "
        f"({comum.num(100 * (r['estimativa_vu'] / vu_avm - 1), 1)}% de diferença)."))

comp = r["comparaveis"].reset_index(drop=True)
tabela = pd.DataFrame({
    "endereço": comp["street_name"] + ", " + comp["street_number"].astype(str),
    "área (m²)": comp["reference_area_m2"].round(0), "padrão": comp["iptu_standard_code"],
    "idade": comp["age_years"], "data": comp["transaction_date"].dt.strftime("%d/%m/%Y"),
    "R$/m²": comp["vu"].round(0), "R$/m² ajustado": comp["vu_ajustado"].round(0),
    "distância (m)": comp["dist_m"].round(0), "d ponderada": comp["d"].round(3),
    "peso (%)": (100 * comp["peso"]).round(1), "usado": comp["usado"],
    "mesmo prédio": comp["building_group"] == imovel["building_group"].iloc[0]})
if mostrar_unidade:
    tabela.insert(1, "complemento", comp["address_unit"].fillna(""))
tabela.index = range(1, len(tabela) + 1)
st.dataframe(tabela, use_container_width=True)

col1, col2 = st.columns(2)
with col1:
    fig = px.histogram(comp, x="vu_ajustado", color=comp["usado"].map({True: "usado", False: "descartado"}),
                       nbins=20, labels={"vu_ajustado": "R$/m² ajustado", "color": ""})
    fig.add_vline(x=r["estimativa_vu"], line_color="red", annotation_text="estimativa")
    for x in (r["ic_inf"], r["ic_sup"]):
        fig.add_vline(x=x, line_dash="dash", line_color="gray")
    fig.update_layout(height=380, margin=dict(t=20, b=10))
    st.plotly_chart(fig, use_container_width=True)
with col2:
    m = mapas.mapa_base(loc["lat"], loc["lon"], zoom=15)
    mapas.adicionar_avaliando(m, loc["lat"], loc["lon"], [f"Estimativa: {comum.reais(r['estimativa_vu'])}/m²"])
    pontos = [{"lat": v["lat"], "lon": v["lon"], "titulo": tabela.iloc[i]["endereço"],
               "linhas": [f"R$/m²: {comum.reais(v['vu'])}", f"Área: {comum.num(v['reference_area_m2'], 0)} m²",
                          f"Data: {v['transaction_date']:%d/%m/%Y}", f"{'usado' if v['usado'] else 'descartado'}"]}
              for i, v in comp.iterrows()]
    mapas.adicionar_numerados(m, pontos)
    mapas.adicionar_raio(m, loc["lat"], loc["lon"], raio or float(comp["dist_m"].max()))
    mapas.adicionar_wms(m)
    st_folium(mapas.finalizar(m), height=380, use_container_width=True, returned_objects=[], key="p8_mapa_res")

avaliando_kml = {"nome": "Avaliando", "lat": loc["lat"], "lon": loc["lon"],
                 "descricao": f"Comparáveis: {comum.reais(r['estimativa_vu'])}/m² · "
                              f"IC80% {comum.reais(r['ic_inf'])} a {comum.reais(r['ic_sup'])}"}
pontos_kml = [{"nome": f"{i}. {p['titulo']}", "lat": p["lat"], "lon": p["lon"],
               "descricao": " · ".join(p["linhas"])} for i, p in enumerate(pontos, start=1)]
st.download_button("Baixar KML (Google Earth)", exportar.kml_pontos(avaliando_kml, pontos_kml),
                   file_name="comparaveis.kml", mime="application/vnd.google-earth.kml+xml")

comum.conceito(latex=True, texto=r"""
**O método comparativo como algoritmo.** Para cada venda da mesma tipologia calcula-se uma distância
que mistura localização e características:

$d^2 = w_{loc}\left(\frac{dist}{s_{loc}}\right)^2 + w_{área}\left(\frac{\Delta \ln área}{s_{área}}\right)^2
+ w_{pad}\left(\frac{\Delta padrão}{s_{pad}}\right)^2 + w_{idade}\left(\frac{\Delta idade}{s_{idade}}\right)^2$

As escalas *s* deixam as variáveis comparáveis: a escala da localização é escolhida pelo usuário e
as demais são o desvio-padrão na tipologia. Os pesos dizem o que importa mais. Ficam as *k* vendas
mais próximas.

**Tratamento.** O R\$/m² pode ser levado à data da avaliação pelo índice temporal e homogeneizado
pelos coeficientes do linear B: cada diferença de área, idade, padrão etc. entre comparável e
avaliando é corrigida pelo efeito estimado no modelo. Depois o saneamento descarta valores
discrepantes (±30% da mediana ou Chauvenet).

**IC 80% e campo de arbítrio.** O IC usa a t de Student sobre a média dos comparáveis usados
(x̄ ± t·s/√n). O campo de arbítrio de ±15% em torno da estimativa é exibido como referência.

**A base de comparáveis** inclui as vendas de 2025 **e** de 2026, as mesmas já saneadas.
**Privacidade:** o número da unidade fica oculto por padrão.
""")
