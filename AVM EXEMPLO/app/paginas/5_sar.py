"""Página 5 — SAR: ρ, efeitos totais, Moran antes/depois e ML × 2SLS."""
import pandas as pd
import streamlit as st

import comum

comum.verificar_artefatos()
st.title("SAR — modelo de defasagem espacial")
st.latex(r"y = \rho\,Wy + X\beta + \varepsilon")
tip = comum.seletor_tipologia("sar_tip")
diag = comum.diagnosticos(tip)
_, extras = comum.modelos(tip)
escolhido = extras["sar_escolhido"]
nomes = {"sar": "10 vizinhos mais próximos (pode ser o mesmo prédio)",
         "sar_outros_predios": "10 vizinhos mais próximos de OUTROS prédios"}

tab = pd.DataFrame([{
    "variante de W": nomes[v] + (" ← usada no ensemble" if v == escolhido else ""),
    "estimador": diag[v]["estimador"], "ρ do 2SLS": round(diag[v]["rho_2sls"], 3),
    "ρ": round(diag[v]["rho"], 3), "erro-padrão de ρ": round(diag[v]["ep_rho"], 4),
    "pseudo-R²": round(diag[v]["pseudo_r2"], 3),
    "I de Moran dos resíduos": round(diag[v]["moran"]["I"], 3),
    "MdAPE fora do fold (%)": round(diag["mdape_sar"][v], 1)} for v in nomes])
st.dataframe(tab, hide_index=True, use_container_width=True)
if (tab["estimador"] == "ML").any():
    st.warning("Nesta tipologia o 2SLS deu ρ fora do intervalo admissível (−1, 1). A hipótese dos "
               "instrumentos (as características dos vizinhos só afetam o meu preço através do preço "
               "deles) foi refutada. O modelo foi reestimado por máxima verossimilhança (ML).")

c1, c2, c3 = st.columns(3)
c1.metric("I de Moran — antes (linear A)", comum.num(diag["linear_A"]["moran"]["I"], 3))
c2.metric("I de Moran — depois (SAR usado)", comum.num(diag[escolhido]["moran"]["I"], 3))
ml = diag["ml_vs_2sls"]
c3.metric(f"ρ ML × 2SLS (amostra de {comum.num(ml['n'], 0)})",
          f"{comum.num(ml['rho_ML'], 3)} × {comum.num(ml['rho_2SLS'], 3)}")

st.subheader("Coeficientes e efeito total (variante usada)")
ef = diag[escolhido]["efeitos"].reset_index().rename(columns={"index": "variável"})
ef = ef[~ef["variável"].str.startswith(("padrao[", "uso["))]
ef.columns = ["variável", "β", "efeito total β/(1−ρ)", "β (%)", "efeito total (%)"]
st.dataframe(ef.round(4), hide_index=True, use_container_width=True)

comum.conceito("""
**A ideia.** O R$/m² de um imóvel se parece com o dos vizinhos. O SAR põe a média dos vizinhos
(Wy) como variável explicativa, com coeficiente ρ. W é a matriz dos 10 vizinhos mais próximos,
cada um com peso 1/10. A localização entra pelos próprios preços da vizinhança, sem setor fiscal.

**Efeito total.** Melhorar uma característica de todos os imóveis de uma região eleva os preços,
que elevam o Wy, que eleva os preços... O efeito somado é β/(1−ρ). Com ρ ≥ 1 essa conta explode:
por isso ρ precisa ficar abaixo de 1.

**2SLS × ML.** O 2SLS usa as características médias dos vizinhos (WX) como instrumento de Wy: é
rápido e escala para 60 mil vendas, mas depende de os instrumentos serem válidos. A máxima
verossimilhança (ML) é exata, mas mais pesada. Quando o 2SLS dá ρ impossível, a hipótese dos
instrumentos foi refutada e usa-se o ML.

**Prever fora da amostra.** Para um imóvel novo, Wy é a média dos 10 vizinhos **do treino**. Na
validação cruzada, os vizinhos vêm só do fold de treino. **Mesmo prédio ou não?** Com vizinhos do
mesmo prédio, o SAR vai melhor quando o prédio já teve vendas (uso real). Sem eles, vai melhor no
prédio novo (grade de 1 km). A pergunta decide a W.
""")
