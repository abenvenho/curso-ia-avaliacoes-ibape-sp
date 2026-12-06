"""Página 4 — CatBoost: importância, SHAP global e dependência parcial."""
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

import comum
from avm import config
from avm.explicabilidade import grupo_de

comum.verificar_artefatos()
st.title("CatBoost — árvores de decisão em sequência")
tip = comum.seletor_tipologia("cat_tip")
diag = comum.diagnosticos(tip)
cat_diag = diag["catboost"]
conjunto, _ = comum.modelos(tip)
cat = conjunto.modelos_["catboost"]

st.caption(f"Árvores escolhidas pelo early stopping espacial: {cat_diag['iteracoes']} "
           "(o modelo final usa 15% a mais, treinado com todos os dados de 2025).")

col1, col2 = st.columns(2)
with col1:
    st.subheader("Importância (CatBoost)")
    imp = cat_diag["importancias"].rename("importância (%)").reset_index().rename(columns={"index": "variável"})
    fig = px.bar(imp.sort_values("importância (%)"), x="importância (%)", y="variável", orientation="h")
    fig.update_layout(height=380, margin=dict(t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)

sg = cat_diag["shap_global"]
shap = pd.DataFrame(sg["shap"], columns=sg["variaveis"])
with col2:
    st.subheader("SHAP global: média de |φ| por grupo")
    por_grupo = shap.abs().T.groupby([grupo_de(v) for v in shap.columns]).sum().T.mean()
    fig = px.bar(por_grupo.sort_values().rename("média |φ| (ln)").reset_index()
                 .rename(columns={"index": "grupo"}), x="média |φ| (ln)", y="grupo", orientation="h")
    fig.update_layout(height=380, margin=dict(t=10, b=10))
    st.plotly_chart(fig, use_container_width=True)

st.subheader("SHAP de cada venda (amostra de 2.000)")
numericas = [v for v in sg["variaveis"] if v not in cat.categoricas]
longo = []
for v in numericas:
    valores = pd.to_numeric(sg["valores"][v], errors="coerce")
    rank = valores.rank(pct=True)
    longo.append(pd.DataFrame({"variável": v, "φ (ln)": shap[v], "valor (percentil)": rank}))
longo = pd.concat(longo)
rng = np.random.default_rng(config.SEED)
longo["y"] = longo["variável"].map({v: i for i, v in enumerate(numericas)}) + rng.uniform(-0.3, 0.3, len(longo))
fig = px.scatter(longo, x="φ (ln)", y="y", color="valor (percentil)", color_continuous_scale="RdBu_r",
                 opacity=0.5, height=420)
fig.update_traces(marker=dict(size=3))
fig.update_layout(yaxis=dict(tickvals=list(range(len(numericas))), ticktext=numericas, title=""),
                  margin=dict(t=10, b=10))
st.plotly_chart(fig, use_container_width=True)
st.caption(comum.md("Cada ponto é uma venda. Vermelho = valor alto da variável; azul = baixo. "
           "À direita de 0 a variável aumenta o R$/m² daquela venda; à esquerda, reduz."))

st.subheader("Dependência parcial")
rotulos = {"ln_area": "ln da área", "idade": "idade (anos)", "andar": "andar", "ln_terreno": "ln do terreno",
           "ln_dist_estacao": "ln da distância à estação", "ln_testada": "ln(1 + testada)",
           "em_condominio": "em condomínio (0/1)"}
opcoes = [v for v in numericas if v in rotulos]
var = st.selectbox("Variável", opcoes, format_func=lambda v: rotulos[v])


@st.cache_data
def dependencia_parcial(tipologia, variavel):
    conj, _ = comum.modelos(tipologia)
    modelo = conj.modelos_["catboost"]
    base = comum.base_treino_tipologia(tipologia).sample(n=400, random_state=config.SEED)
    grade = np.unique(np.nanquantile(base[variavel], np.linspace(0.02, 0.98, 25)))
    medias = []
    for g in grade:
        tmp = base.copy()
        tmp[variavel] = g
        medias.append(np.exp(modelo.predict(tmp)).mean())
    return pd.DataFrame({variavel: grade, "R$/m² médio previsto": medias})


pdp = dependencia_parcial(tip, var)
x_rotulo = rotulos[var]
if var.startswith("ln_"):
    pdp["valor original"] = np.exp(pdp[var]) - (1 if var == "ln_testada" else 0)
    x_col, x_rotulo = "valor original", x_rotulo.replace("ln da ", "").replace("ln do ", "").replace("ln(1 + testada)", "testada (m)")
else:
    x_col = var
fig = px.line(pdp, x=x_col, y="R$/m² médio previsto", markers=True, labels={x_col: x_rotulo})
fig.update_layout(height=360, margin=dict(t=10, b=10))
st.plotly_chart(fig, use_container_width=True)

comum.conceito("""
**Como o CatBoost aprende.** Ele soma centenas de árvores pequenas; cada nova árvore corrige o erro
das anteriores (*gradient boosting*). A localização entra pelas coordenadas: cada corte em x ou y
divide o mapa em retângulos. As coordenadas giradas 45° permitem cortes na diagonal. Setor, padrão
e uso são categorias nativas.

**Early stopping espacial.** 15% das células de 1 km ficam de fora durante o treino; o número de
árvores para quando o erro nelas deixa de cair. Isso evita decorar o treino.

**SHAP.** Para cada venda, φ de uma variável é quanto ela afastou a previsão (em ln) da média. A
soma dos φ mais o valor-base dá exatamente a previsão. A média de |φ| mede a importância global.

**Dependência parcial.** Fixa a variável num valor, mantém o resto como está em 400 vendas reais e
tira a média das previsões. Mostra a forma do efeito (curvas, patamares), mas mistura interações.

**Árvores não extrapolam.** Fora da faixa dos dados de treino a curva fica plana. Por isso o tempo
é tratado por fora, com o índice do modelo linear.
""")
