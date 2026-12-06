"""Página 2 — Dados: análise exploratória, saneamento e mapa das vendas."""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

import comum
from avm import config

comum.verificar_artefatos()
st.title("Dados — guias de ITBI de São Paulo")
tip = comum.seletor_tipologia("dados_tip")
nome = comum.NOMES[tip]

treino, teste = comum.dados("treino"), comum.dados("teste")
d = treino[treino.property_type == tip].copy()
d["vu"] = d["declared_price_brl"] / d["reference_area_m2"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Vendas 2025 (treino)", comum.num(len(d), 0))
c2.metric("Vendas 2026 (teste)", comum.num(int((teste.property_type == tip).sum()), 0))
c3.metric("R$/m² mediano", comum.reais(d["vu"].median()))
c4.metric("Área mediana", f"{comum.num(d['reference_area_m2'].median(), 0)} m²")
comum.aviso_area_iptu()

st.subheader("Saneamento")
san = comum.relatorio_csv("saneamento.csv")
san = san[["arquivo", "regra", tip]].rename(columns={tip: f"guias ({nome})"})
st.dataframe(san, hide_index=True, use_container_width=True)

col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Distribuição do R$/m²")
    fig = px.histogram(d, x="vu", nbins=80, labels={"vu": "R$/m² (área IPTU)"})
    fig.update_layout(yaxis_title="vendas", height=330, margin=dict(t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)
with col_b:
    st.subheader("Índice temporal (dez/2025 = 100)")
    ind = comum.relatorio_csv("indice_temporal.csv")
    ind = ind[ind["tipologia"] == tip]
    fig = px.line(ind, x="mes", y=["indice", "indice_tendencia"], markers=True,
                  labels={"value": "índice", "mes": "", "variable": ""})
    fig.for_each_trace(lambda t: t.update(name={"indice": "dummies de mês",
                                                "indice_tendencia": "tendência linear"}[t.name]))
    fig.update_layout(height=330, margin=dict(t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)

st.subheader("Mapa das vendas de 2025")
amostra = d.sample(n=min(15000, len(d)), random_state=config.SEED)
amostra["R$/m²"] = amostra["vu"].round(0)
fig = px.scatter_map(amostra, lat="lat", lon="lon", color=np.log10(amostra["vu"]),
                     color_continuous_scale="Viridis", hover_data={"R$/m²": True, "lat": False,
                                                                   "lon": False},
                     zoom=9.5, height=520, map_style="carto-positron")
fig.update_traces(marker=dict(size=4, opacity=0.6))
fig.update_layout(coloraxis_colorbar=dict(title="R$/m²", tickvals=[3, 3.5, 4, 4.3],
                                          ticktext=["1.000", "3.162", "10.000", "20.000"]),
                  margin=dict(t=0, b=0, l=0, r=0))
st.plotly_chart(fig, use_container_width=True)
st.caption(f"Amostra de {comum.num(len(amostra), 0)} vendas. Cor em escala logarítmica.")

if tip == "apartment":
    st.subheader("Andar extraído do complemento")
    ap = pd.concat([treino, teste])
    ap = ap[ap.property_type == "apartment"]
    met = ap["andar_metodo"].value_counts().rename_axis("método").reset_index(name="vendas")
    met["%"] = (100 * met["vendas"] / met["vendas"].sum()).round(1)
    st.dataframe(met, hide_index=True)
    st.caption(f"Taxa de sucesso: {comum.num(100 * ap['andar'].notna().mean(), 1)}% "
               "(regra detalhada em `avm/dados.py`, função `extrair_andar`).")

comum.conceito("""
**Saneamento é parte do modelo.** As regras (corte de datas, vendas em lote, área mínima, extremos
de R$/m²) são objetivas, contadas e aplicadas **iguais** ao teste, com limites calculados só no
treino: nada do teste é usado para limpar o teste.

**Vendas em lote.** Quando vários imóveis do mesmo prédio são vendidos no mesmo dia pelo mesmo
preço, o preço por unidade costuma ser rateado e não negociado. A IAAO recomenda tratar com
cautela vendas de múltiplos imóveis; aqui foram excluídas.

**Índice temporal.** Estima-se o "preço do mesmo imóvel" a cada mês, controlando características e
setor. Em 2025 o índice ficou quase plano, mas em jan/2026 deu um salto. Uma tendência estimada
num período não garante a do período seguinte: hipótese refutada pelo teste 2026.
""")
