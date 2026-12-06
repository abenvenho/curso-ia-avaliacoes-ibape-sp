"""Página 6 — Ensemble e validação: métricas, pesos, esquemas e cobertura dos intervalos."""
import pandas as pd
import plotly.express as px
import streamlit as st

import comum

comum.verificar_artefatos()
st.title("Ensemble e validação")

val = comum.relatorio_csv("validacao.csv")
NOME_ESQ = {"aleatoria": "aleatória", "edificio": "por prédio", "grade_1km": "grade 1 km (principal)",
            "regioes_hackathon": "10 regiões (estresse)", "temporal": "temporal 2026"}
NOME_MOD = {"linear_A": "Linear A", "linear_B": "Linear B", "catboost": "CatBoost", "sar": "SAR (10 viz.)",
            "sar_outros_predios": "SAR (outros prédios)", "media_simples": "Média simples",
            "ensemble": "Ensemble"}
val["esquema_nome"] = val["esquema"].map(NOME_ESQ)
val["modelo_nome"] = val["modelo"].map(NOME_MOD)
val["tipologia_nome"] = val["tipologia"].map(comum.NOMES)

st.subheader("O mesmo ensemble, cinco maneiras de medir o erro")
ens = val[val["modelo"] == "ensemble"]
fig = px.bar(ens, x="tipologia_nome", y="MdAPE_%", color="esquema_nome", barmode="group",
             category_orders={"esquema_nome": list(NOME_ESQ.values())},
             labels={"MdAPE_%": "MdAPE (%)", "tipologia_nome": "", "esquema_nome": "esquema"})
fig.update_layout(height=380, margin=dict(t=10, b=10))
st.plotly_chart(fig, use_container_width=True)

st.subheader("Pesos do ensemble (NNLS, estimados na grade de 1 km)")
st.dataframe(comum.relatorio_csv("validacao_pesos.csv").round(3), hide_index=True, use_container_width=True)

st.subheader("Métricas por modelo")
c1, c2 = st.columns(2)
tip = comum.TIPO_POR_NOME[c1.selectbox("Tipologia", list(comum.NOMES.values()))]
esq = c2.selectbox("Esquema", list(NOME_ESQ), index=2, format_func=lambda e: NOME_ESQ[e])
t = val[(val["tipologia"] == tip) & (val["esquema"] == esq)]
colunas = {"modelo_nome": "modelo", "nivel_mediana_razao": "nível", "MdAPE_%": "MdAPE (%)",
           "MAPE_%": "MAPE (%)", "dentro_10%": "±10% (%)", "dentro_20%": "±20% (%)", "COD": "COD",
           "PRD": "PRD", "R2_ln": "R² (ln)"}
st.dataframe(t[list(colunas)].rename(columns=colunas).round(3), hide_index=True, use_container_width=True)

st.subheader("Teste 2026: prédio já visto × prédio novo")
st.dataframe(comum.relatorio_csv("validacao_predio_visto.csv").round(1), hide_index=True,
             use_container_width=True)

st.subheader("Correção temporal no teste 2026")
st.dataframe(comum.relatorio_csv("validacao_tempo.csv").round(3), hide_index=True, use_container_width=True)
st.dataframe(comum.relatorio_csv("validacao_a_posteriori.csv").round(3), hide_index=True,
             use_container_width=True)
st.caption("A segunda tabela é um diagnóstico **a posteriori** (usa o teste): quanto o erro cairia "
           "se o nível de preços de 2026 fosse conhecido de antemão.")

st.subheader("Intervalos: prometeu X%, cobriu Y%")
cob = comum.relatorio_csv("validacao_cobertura.csv")
st.dataframe(cob.round(1), hide_index=True, use_container_width=True)

st.subheader("Grau de precisão (NBR 14653-2) do linear B no teste 2026")
st.dataframe(comum.relatorio_csv("validacao_precisao.csv").round(1), hide_index=True, use_container_width=True)
st.caption("Faixas da NBR 14653-2:2011 (conferir no texto vigente): III ≤ 30%, II ≤ 40%, I ≤ 50% de "
           "amplitude do IC 80% da estimativa central.")

comum.conceito("""
**Por que vários esquemas de validação?** O erro depende da pergunta. A validação **aleatória**
mistura unidades do mesmo prédio no treino e no teste, e o erro parece menor do que é. **Por
prédio** e **grade de 1 km** simulam avaliar um prédio novo. As **10 regiões** simulam avaliar um
bairro sem nenhum dado. O **temporal** simula o uso real: treinar no passado e avaliar o futuro.

**Métricas IAAO.** Razão = previsto / preço. *Nível* (mediana da razão) mostra se o modelo
sub ou superavalia. O COD mede a uniformidade e o PRD mede a regressividade: acima de 1,03, os
imóveis caros saem subavaliados.

**Ensemble NNLS.** Os pesos (≥ 0, somam 1) saem das previsões **fora do fold**. Com previsões
dentro da amostra, ganharia o modelo que mais decora. Se um modelo recebe peso ≈ 0, ele não
acrescenta informação aos outros.

**Predição conformal.** A margem do intervalo é o quantil dos erros fora do fold. A garantia vale
se o futuro se parece com o passado. Por isso medimos a cobertura no teste 2026.

**IC × intervalo de predição.** O IC da estimativa central (o da NBR) diz onde está a **média** de
imóveis iguais: com muitos dados ele é estreitíssimo e cobre poucos preços individuais. O intervalo
de **predição** diz onde deve cair o preço de **um** imóvel.
""")
