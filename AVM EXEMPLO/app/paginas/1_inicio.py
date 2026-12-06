"""Página 1 — Início: o que é um AVM, o caminho dos dados e os avisos."""
import streamlit as st

import comum

st.title("AVM didático — ITBI/IPTU São Paulo")
from avm import config
if config.MODO_NUVEM:
    st.info("Versão publicada para o curso: os dados de vendas não trazem o SQL nem o número da "
            "unidade. A busca por SQL usa só o cadastro de lotes do GeoSampa.")
st.markdown(
    "Um **AVM** (*Automated Valuation Model*) é um modelo que estima o valor de mercado de um "
    "imóvel a partir de dados de transações, de forma automática e reprodutível. Este app mostra, "
    "passo a passo, como um AVM é construído e **testado**: cada escolha de modelagem é tratada "
    "como uma hipótese a ser confrontada com dados que o modelo não viu.")

st.subheader("O caminho, das guias de ITBI ao valor")
st.graphviz_chart("""
digraph {
  rankdir=LR; node [shape=box, style="rounded,filled", fillcolor="#eef3fb", fontname="Helvetica"];
  itbi [label="Guias de ITBI\\n2025 (treino)\\n2026 (teste)"];
  san [label="Saneamento\\n(datas, lotes,\\náreas, extremos)"];
  var [label="Variáveis\\n(área, idade, padrão,\\nandar, terreno,\\nlocalização)"];
  lin [label="Regressão linear\\n(NBR 14653-2)"];
  cat [label="CatBoost\\n(árvores)"];
  sar [label="SAR\\n(preço dos vizinhos)"];
  ens [label="Ensemble\\n(pesos NNLS)", fillcolor="#fde9d9"];
  int [label="Intervalos\\n(predição conformal)", fillcolor="#fde9d9"];
  val [label="Validação fora da amostra\\naleatória × espacial × temporal", fillcolor="#e2f0d9"];
  aval [label="Avaliação de um imóvel\\nvalor, intervalo, SHAP,\\ncomparáveis, mapa, KML", fillcolor="#fff2cc"];
  itbi -> san -> var; var -> lin; var -> cat; var -> sar;
  lin -> ens; cat -> ens; sar -> ens; ens -> int; ens -> val; int -> val; ens -> aval; int -> aval;
}""")

st.subheader("Avisos sobre os dados")
st.markdown(comum.md("""
- **Preço declarado ≠ valor de mercado.** É o valor informado na guia de ITBI. A razão preço/valor
  venal de referência tem mediana 1,3, mas varia muito.
- **Área do IPTU.** Para apartamentos inclui a área comum: o R$/m² não é comparável ao de anúncio.
- **Mesmo prédio = mesma coordenada.** Quase metade das vendas está em prédios com 5 ou mais vendas.
  Por isso a validação aleatória engana, e a validação principal é por **grade de 1 km**.
- **Vendas em lote** (mesmo prédio, data e preço) foram removidas: o preço costuma ser rateado.
- **Os CSVs já vieram podados** em R$/m² e em preço/valor venal, por um saneamento anterior cujas
  regras não conhecemos.
- **2026 ficou mais caro que 2025** (salto de ≈ 5% em jan/2026): treinado em 2025, o modelo
  subavalia 2026 em 5 a 7% nos residenciais.
- Faltam dormitórios e vagas. O andar foi extraído do complemento do endereço (95% dos apartamentos).
"""))

st.subheader("Como usar")
st.markdown("""
As páginas seguem os módulos do curso. **2 a 6** mostram os dados, os modelos e a validação.
**7 Avaliar imóvel**: escolha o local no mapa (ou pelo SQL), preencha as características e veja o
valor, os intervalos e a explicação (SHAP). **8 Comparáveis**: o mesmo imóvel avaliado pelo método
comparativo, com pesos e filtros ajustáveis.
""")

comum.conceito("""
**Modelo × método.** Um AVM não substitui o laudo: ele dá uma estimativa *em massa* com erro
conhecido. O erro é medido **fora da amostra**: avaliamos imóveis que o modelo não viu no treino.
Um modelo que acerta muito dentro da amostra e erra fora dela apenas decorou os dados.

**Três famílias de modelos.** A regressão linear (a da NBR 14653-2) é transparente e tem
intervalos clássicos. O CatBoost (árvores de decisão em sequência) capta interações e
não-linearidades sozinho. O SAR usa o preço dos vizinhos como variável (localização "endógena").
O **ensemble** combina os três com pesos estimados fora da amostra.

**Popper no AVM.** Cada componente é uma hipótese ("o SAR melhora o ensemble", "a correção
temporal ajuda"). Se o teste não mostra ganho, o resultado é registrado, não escondido.
""")
