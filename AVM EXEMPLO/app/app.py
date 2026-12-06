"""
AVM didático — ITBI/IPTU São Paulo (curso IBAPE-SP).

Como abrir: duplo clique em `iniciar_app.command` (Mac) ou, no Terminal, na
pasta do projeto:
    ~/.venvs/avm-ibape/bin/python -m streamlit run app/app.py

O app NÃO treina nada: usa os modelos gravados pelos scripts 01–03.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
for caminho in (RAIZ, RAIZ / "app"):
    if str(caminho) not in sys.path:
        sys.path.insert(0, str(caminho))

import streamlit as st

st.set_page_config(page_title="AVM didático — IBAPE-SP", page_icon="🏙️", layout="wide")

paginas = [
    st.Page("paginas/1_inicio.py", title="1. Início", icon="🏠", default=True),
    st.Page("paginas/2_dados.py", title="2. Dados", icon="🗂️"),
    st.Page("paginas/3_linear.py", title="3. Modelo linear", icon="📏"),
    st.Page("paginas/4_catboost.py", title="4. CatBoost", icon="🌳"),
    st.Page("paginas/5_sar.py", title="5. SAR (espacial)", icon="🗺️"),
    st.Page("paginas/6_ensemble.py", title="6. Ensemble e validação", icon="🎯"),
    st.Page("paginas/7_avaliar.py", title="7. Avaliar imóvel", icon="🧮"),
    st.Page("paginas/8_comparaveis.py", title="8. Comparáveis (KNN)", icon="📍"),
    st.Page("paginas/9_mapas.py", title="9. Mapas de valor", icon="🌡️"),
    st.Page("paginas/10_geosampa.py", title="10. GeoSampa", icon="🏛️"),
]
st.navigation(paginas).run()
