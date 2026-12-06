"""
Funções compartilhadas pelas páginas do app: carregamento (em cache), formatação
de números em português e os componentes de entrada do avaliando (localização
e características), usados nas páginas "Avaliar imóvel" e "Comparáveis".

O imóvel em avaliação fica em st.session_state["avaliando"] e é o mesmo nas
duas páginas.
"""
import joblib
import numpy as np
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from avm import config, geosampa, mapas
from avm.avaliacao import CAMPOS, USOS, carregar_modelos, descricao_padrao
from avm.dados import rotulo_mes
from avm.localizacao import Localizador, normalizar_sql

NOMES = config.NOME_TIPOLOGIA
TIPO_POR_NOME = {v: k for k, v in NOMES.items()}


# ---------------------------------------------------------------------------
# Carregamento (uma vez por sessão do servidor)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner="Carregando modelos...")
def modelos(tipologia):
    return carregar_modelos(tipologia)


@st.cache_resource(show_spinner="Carregando quadras fiscais e estações...")
def localizador():
    return Localizador()


# As tabelas de vendas ficam em cache_resource: UMA cópia na memória,
# compartilhada por todos os usuários (as páginas nunca as alteram no lugar).
@st.cache_resource(show_spinner="Carregando dados...")
def dados(conjunto="treino"):
    return pd.read_parquet(config.PASTA_CACHE / f"dados_{conjunto}.parquet")


@st.cache_resource
def dados_todos():
    """Treino (2025) + teste (2026): a base de comparáveis."""
    return pd.concat([dados("treino"), dados("teste")], ignore_index=True)


@st.cache_resource
def base_treino_tipologia(tipologia):
    """Vendas de 2025 da tipologia, na MESMA ordem usada no treino do SAR."""
    d = dados("treino")
    return d[d.property_type == tipologia].reset_index(drop=True)


@st.cache_resource
def diagnosticos(tipologia):
    return joblib.load(config.PASTA_MODELOS / tipologia / "diagnosticos.joblib")


@st.cache_resource(show_spinner="Carregando camadas do GeoSampa...")
def camadas_geosampa():
    """Camadas do GeoSampa em cache (script 04). Vazio se ainda não baixadas."""
    return {n: geosampa.carregar_camada(n) for n in geosampa.camadas_disponiveis()}


@st.cache_data(show_spinner=False)
def ficha_urbanistica(x, y):
    camadas = camadas_geosampa()
    return geosampa.ficha_urbanistica(x, y, camadas) if camadas else {}


def mostrar_ficha(local):
    ficha = ficha_urbanistica(local["x_utm"], local["y_utm"])
    with st.expander("Ficha urbanística (GeoSampa)", expanded=False):
        if not ficha:
            st.info("As camadas do GeoSampa ainda não foram baixadas (rode o script 04).")
            return
        st.table(pd.DataFrame({"item": list(ficha), "informação": list(ficha.values())}).set_index("item"))
        st.caption("Fonte: GeoSampa (Prefeitura de São Paulo), camadas em cache do script 04. "
                   "Zoneamento da Lei 18.081/2024 (vigente).")


@st.cache_data(show_spinner=False)
def mapa_geojson(nome):
    """GeoJSON pré-calculado pelo script 05 (cache/mapas)."""
    import geopandas as gpd
    caminho = config.PASTA_CACHE / "mapas" / f"{nome}.geojson"
    return gpd.read_file(caminho) if caminho.exists() else None


@st.cache_data
def relatorio_csv(nome):
    return pd.read_csv(config.PASTA_RELATORIOS / nome, dtype={"tipologia": str})


def verificar_artefatos():
    faltando = [t for t in config.TIPOLOGIAS
                if not (config.PASTA_MODELOS / t / "conjunto_final.joblib").exists()]
    if faltando or not (config.PASTA_CACHE / "dados_treino.parquet").exists():
        st.error("Os modelos ainda não foram treinados. Rode, na pasta do projeto, os scripts "
                 "01, 02 e 03 (veja o README).")
        st.stop()


# ---------------------------------------------------------------------------
# Formatação
# ---------------------------------------------------------------------------
def reais(x, casas=0):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    texto = f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {texto}"


def num(x, casas=1):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    return f"{x:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def md(texto):
    """Escapa o cifrão para o Markdown do Streamlit (dois "$" viram fórmula LaTeX)."""
    return texto.replace("\\$", "$").replace("$", "\\$")


def conceito(texto, latex=False):
    """Quadro "Conceito" (explicação didática). Com latex=False os cifrões são
    escapados; com latex=True o texto pode ter fórmulas entre $...$."""
    with st.expander("Conceito", expanded=False):
        st.markdown(texto if latex else md(texto))


def aviso_area_iptu():
    st.caption(md("⚠️ A área é a **área construída do IPTU**. Para apartamentos ela inclui a área "
                  "comum (mediana ≈ 102 m²): o R$/m² daqui **não** é comparável ao R$/m² de anúncio, "
                  "que usa área privativa."))


def seletor_tipologia(chave, indice=0):
    nome = st.radio("Tipologia", list(NOMES.values()), index=indice, horizontal=True, key=chave)
    return TIPO_POR_NOME[nome]


def seletor_tipologia_avaliando(prefixo):
    """Tipologia do avaliando (acompanha o SQL buscado e vale para as duas páginas)."""
    av = avaliando()
    tip = seletor_tipologia(f"widget_{prefixo}_tip", indice=config.TIPOLOGIAS.index(av["tipologia"]))
    av["tipologia"] = tip
    return tip


def limpar_widgets():
    """Apaga o estado dos campos do formulário para que eles voltem a ler o
    avaliando (usado quando a busca por SQL preenche as características)."""
    for chave in list(st.session_state.keys()):
        if str(chave).startswith("widget_"):
            del st.session_state[chave]


# ---------------------------------------------------------------------------
# Avaliando compartilhado entre páginas
# ---------------------------------------------------------------------------
def avaliando():
    if "avaliando" not in st.session_state:
        loc = localizador().localizar(lon=-46.6565, lat=-23.5614)   # Av. Paulista, perto do MASP
        st.session_state["avaliando"] = {
            "tipologia": "apartment", "local": loc, "building_group": None, "origem": "padrão",
            "caract": {t: {c: v for c, _, v in CAMPOS[t]} for t in config.TIPOLOGIAS},
            "mes": config.MES_DATA_BASE, "sql": ""}
    return st.session_state["avaliando"]


def _caract_da_venda(linha):
    """Características de uma venda dos dados, no formato do formulário."""
    c = {"built_area_m2": float(linha["built_area_m2"]), "lot_area_m2": float(linha["lot_area_m2"]),
         "undivided_share": float(linha["undivided_share"]), "frontage_m": float(linha["frontage_m"]),
         "age_years": float(linha["age_years"]), "iptu_standard_code": str(linha["iptu_standard_code"]),
         "iptu_use_code": str(linha["iptu_use_code"])}
    if not pd.isna(linha.get("andar", np.nan)):
        c["andar"] = float(linha["andar"])
    return c


def entrada_local(prefixo):
    """Escolha da localização: clique no mapa, SQL ou latitude/longitude."""
    av = avaliando()
    modo = st.radio("Como informar a localização?",
                    ["Clicar no mapa", "SQL (cadastro do IPTU)", "Latitude e longitude"],
                    horizontal=True, key=f"{prefixo}_modo")
    loc = av["local"]

    if modo == "Clicar no mapa":
        m = mapas.mapa_base(loc["lat"], loc["lon"], zoom=15)
        mapas.adicionar_avaliando(m, loc["lat"], loc["lon"])
        saida = st_folium(mapas.finalizar(m), height=380, use_container_width=True,
                          returned_objects=["last_clicked"], key=f"{prefixo}_mapa")
        clique = (saida or {}).get("last_clicked")
        if clique and (abs(clique["lat"] - loc["lat"]) > 1e-7 or abs(clique["lng"] - loc["lon"]) > 1e-7):
            av["local"] = localizador().localizar(lon=clique["lng"], lat=clique["lat"])
            av["building_group"], av["origem"] = None, "clique no mapa"
            st.rerun()

    elif modo == "SQL (cadastro do IPTU)":
        col1, col2 = st.columns([3, 1])
        texto = col1.text_input("SQL (11 dígitos, ex. 049.286.1202-7)", value=av.get("sql", ""),
                                key=f"{prefixo}_sql")
        if col2.button("Buscar", key=f"{prefixo}_buscar", use_container_width=True):
            sql = normalizar_sql(texto)
            base = dados_todos()
            if "cadastral_key_sql" in base.columns:
                achados = base[base["cadastral_key_sql"] == sql].sort_values("transaction_date")
            else:   # versão publicada: as vendas não trazem o SQL
                achados = base.iloc[0:0]
            if not achados.empty:
                v = achados.iloc[-1]
                av["tipologia"] = v["property_type"]
                av["local"] = localizador().localizar(x=v["x_utm"], y=v["y_utm"])
                av["caract"][v["property_type"]] = _caract_da_venda(v)
                av["building_group"], av["origem"], av["sql"] = v["building_group"], f"SQL {sql}", sql
                limpar_widgets()
                av["mensagem"] = (f"SQL encontrado nas guias de ITBI ({len(achados)} venda(s)); "
                                  "características preenchidas com a venda mais recente.")
                st.rerun()
            lote = None
            if sql:
                try:
                    lote = geosampa.buscar_lote(sql)
                except Exception:
                    st.warning("Não foi possível consultar o cadastro de lotes do GeoSampa (sem internet?).")
            if lote:
                av["local"] = localizador().localizar(x=lote["x_utm"], y=lote["y_utm"])
                c = av["caract"][av["tipologia"]]
                if pd.notna(lote["area_terreno"]):
                    c["lot_area_m2"] = float(lote["area_terreno"])
                av["building_group"], av["origem"], av["sql"] = None, f"lote {sql} (GeoSampa)", sql
                limpar_widgets()
                av["mensagem"] = (f"Lote encontrado no cadastro do GeoSampa: {lote['endereco']} · terreno "
                        f"{num(lote['area_terreno'], 0)} m² · construída {num(lote['area_construida'], 0)} m² "
                                  f"· uso: {lote['uso']}. Área do terreno preenchida; confira as demais "
                                  "características.")
                st.rerun()
            centro = localizador().centroide_quadra(sql[:6]) if sql else None
            if centro:
                av["local"] = localizador().localizar(x=centro[0], y=centro[1])
                av["building_group"], av["origem"], av["sql"] = None, f"centro da quadra {sql[:6]}", sql
                st.info("SQL sem venda nos dados e sem lote próprio no cadastro (unidades de condomínio "
                        "não têm polígono de lote); usei o centro da quadra fiscal. Preencha as características.")
            else:
                st.warning("SQL não encontrado nas vendas nem nas quadras fiscais.")

    else:
        col1, col2, col3 = st.columns([2, 2, 1])
        lat = col1.number_input("Latitude", value=float(loc["lat"]), format="%.6f", key=f"{prefixo}_lat")
        lon = col2.number_input("Longitude", value=float(loc["lon"]), format="%.6f", key=f"{prefixo}_lon")
        if col3.button("Usar", key=f"{prefixo}_usar", use_container_width=True):
            av["local"] = localizador().localizar(lon=lon, lat=lat)
            av["building_group"], av["origem"] = None, "lat/lon"
            st.rerun()

    loc = av["local"]
    if av.get("mensagem"):
        st.info(av.pop("mensagem"))
    quadra = "" if loc.get("quadra_aproximada") else f"quadra {loc['quadra']} · "
    st.caption(f"📍 {num(loc['lat'], 6)}, {num(loc['lon'], 6)} · setor fiscal **{loc['setor']}** · "
               f"{quadra}{num(loc['dist_estacao_m'], 0)} m da estação "
               f"{loc['estacao']} · origem: {av['origem']}")
    if loc["fora_da_area"]:
        st.warning("O ponto está a mais de 300 m de qualquer quadra fiscal: provavelmente fora da "
                   "área urbana mapeada. O resultado não é confiável.")
    return loc


@st.cache_data
def opcoes_padrao(tipologia):
    d = dados("treino")
    cont = d[d.property_type == tipologia]["iptu_standard_code"].value_counts()
    return [c for c in cont.index if cont[c] >= config.MIN_OBS_CATEGORIA]


def entrada_caracteristicas(tipologia, prefixo):
    """Formulário das características; devolve o dicionário preenchido."""
    av = avaliando()
    atual = av["caract"][tipologia]
    valores = {}
    colunas = st.columns(3)
    for i, (campo, rotulo, padrao) in enumerate(CAMPOS[tipologia]):
        col = colunas[i % 3]
        v = atual.get(campo, padrao)
        chave = f"widget_{prefixo}_{tipologia}_{campo}"
        if campo == "iptu_standard_code":
            opcoes = opcoes_padrao(tipologia)
            if str(v) not in opcoes:
                opcoes = [str(v)] + opcoes
            valores[campo] = col.selectbox(rotulo, opcoes, index=opcoes.index(str(v)),
                                           format_func=lambda c: f"{c} — {descricao_padrao(c)}", key=chave)
        elif campo == "iptu_use_code":
            opcoes = {"house": ["10", "14"], "commercial": ["30", "40", "41", "42"]}[tipologia]
            valores[campo] = col.selectbox(rotulo, opcoes, index=opcoes.index(str(v)) if str(v) in opcoes else 0,
                                           format_func=lambda c: f"{c} — {USOS[c]}", key=chave)
        elif campo == "undivided_share":
            valores[campo] = col.number_input(rotulo, min_value=0.00001, max_value=1.0, value=float(v),
                                              step=0.001, format="%.5f", key=chave)
        else:
            valores[campo] = col.number_input(rotulo, min_value=0.0, value=float(v), step=1.0, key=chave)
    av["caract"][tipologia] = valores
    return valores


def entrada_data(prefixo):
    av = avaliando()
    meses = list(range(-1, 20))
    mes = st.select_slider("Data de referência da avaliação", options=meses, value=av["mes"],
                           format_func=rotulo_mes, key=f"{prefixo}_mes")
    if mes > config.MES_DATA_BASE:
        st.caption("Os modelos foram treinados com vendas de 2025. A projeção para 2026 usa a "
                   "tendência de 2025, praticamente nula; no teste, as vendas de 2026 saíram "
                   "**5 a 7% acima** do que o modelo previu (ver página Ensemble e validação).")
    av["mes"] = mes
    return mes
