"""Página 3 — Modelo linear: diagnósticos NBR 14653-2, versão A × B, Moran e LISA."""
import numpy as np
import pandas as pd
import streamlit as st

import comum
from avm import config

comum.verificar_artefatos()
st.title("Regressão linear (MQO)")
tip = comum.seletor_tipologia("lin_tip")
diag = comum.diagnosticos(tip)
lA, lB = diag["linear_A"], diag["linear_B"]

st.subheader("Versão A (sem localização) × versão B (efeito fixo de setor fiscal)")
linhas = [("n (vendas)", "n", 0), ("k (parâmetros)", "k", 0), ("R²", "r2", 3),
          ("R² ajustado", "r2_ajustado", 3), ("F", "F", 1),
          ("Erro-padrão dos resíduos (ln)", "erro_padrao_residuos", 3),
          ("Jarque-Bera — p-valor", "p_jarque_bera", 4), ("Breusch-Pagan — p-valor", "p_breusch_pagan", 4),
          ("Vendas com D de Cook > 4/n", "n_cook_acima_4n", 0)]
tab = pd.DataFrame([{"estatística": r, "A": comum.num(float(lA["diag"][c]), k),
                     "B": comum.num(float(lB["diag"][c]), k)} for r, c, k in linhas]
                   + [{"estatística": "I de Moran dos resíduos", "A": comum.num(lA["moran"]["I"], 3),
                       "B": comum.num(lB["moran"]["I"], 3)},
                      {"estatística": "z do I de Moran", "A": comum.num(lA["moran"]["z"], 1),
                       "B": comum.num(lB["moran"]["z"], 1)}])
st.dataframe(tab, hide_index=True, use_container_width=True)

st.subheader("Coeficientes do linear B (sem os efeitos de setor)")
coef = lB["coef"].reset_index().rename(columns={"index": "variável"})
coef["efeito (%)"] = np.where(coef["variável"] == "const", np.nan, coef["efeito_pct"])
coef = coef[["variável", "coeficiente", "erro_padrao", "t", "p_valor", "efeito (%)"]]
st.dataframe(coef.round(4), hide_index=True, use_container_width=True)
s = lB["setores"]
st.caption(f"{s['n_dummies']} efeitos de setor fiscal, em relação ao setor {s['referencia']}: de "
           f"{comum.num(s['efeito_min_%'], 0)}% a {comum.num(s['efeito_max_%'], 0)}% "
           f"(mediana {comum.num(s['efeito_mediana_%'], 0)}%).")

col1, col2 = st.columns([1, 2])
with col1:
    st.subheader("VIF")
    st.dataframe(lB["vif"].rename("VIF").round(2).reset_index().rename(columns={"index": "variável"}),
                 hide_index=True)
with col2:
    st.subheader("Resíduos (linear B)")
    st.image(str(config.PASTA_RELATORIOS / "figuras" / f"residuos_{tip}_linear_B.png"))

st.subheader("Mapas LISA dos resíduos: onde o modelo erra junto")
c1, c2 = st.columns(2)
c1.image(str(config.PASTA_RELATORIOS / "figuras" / f"lisa_{tip}_linear_A.png"), caption="Versão A")
c2.image(str(config.PASTA_RELATORIOS / "figuras" / f"lisa_{tip}_linear_B.png"), caption="Versão B")

comum.conceito("""
**Leitura dos coeficientes.** A variável dependente é ln(R$/m²); "efeito (%)" = e^β − 1. Para
variáveis em ln (área, terreno, distância), β é uma elasticidade: dobrar a área muda o R$/m² em
2^β − 1. Padrão e setor são dummies em relação à categoria mais frequente.

**Testes clássicos com muitos dados.** Com dezenas de milhares de vendas, Jarque-Bera e
Breusch-Pagan rejeitam quase sempre: detectam desvios pequenos. O que importa é o tamanho do
desvio (gráficos) e o desempenho **fora da amostra**.

**I de Moran e LISA.** Se os resíduos de vizinhos se parecem (I de Moran > 0), falta localização
no modelo. A versão A deixa muita estrutura; o efeito fixo de setor reduz, mas sobra a variação
**dentro** do setor (sobretudo entre unidades do mesmo prédio). Vermelho (alto-alto): o modelo
subavalia uma região inteira; azul (baixo-baixo): superavalia.

**VIF.** Idade e idade² são colineares por construção: isso infla o VIF, mas não prejudica a
previsão, que é o objetivo de um AVM.
""")
