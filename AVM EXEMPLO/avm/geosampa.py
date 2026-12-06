"""
GeoSampa (Prefeitura de São Paulo): download das camadas por WFS, cache local,
ficha urbanística de um ponto e junção espacial com as vendas.

WFS (dados vetoriais):  https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs
WMS (imagens p/ mapa):  https://wms.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wms
Sistema de coordenadas: EPSG:31983 (SIRGAS 2000 / UTM 23S), o mesmo dos dados de ITBI.

O app usa o CACHE (cache/geosampa/*.gpkg), gravado pelo script 04. A consulta
ao vivo só é usada para o cadastro de lotes (lote_cidadao, 1,7 milhão de lotes,
grande demais para baixar inteiro) na busca por SQL.

Zoneamento: a camada `zoneamento_2016_map1` é o zoneamento de 2016 (Lei
16.402/2016). O GeoSampa publica o zoneamento VIGENTE, revisto em 2024 (Lei
18.081/2024), na camada `perimetro_zona_lei_18081_24`, que é a usada aqui
(as vendas são de 2025–2026).
"""
import time

import geopandas as gpd
import numpy as np
import pandas as pd
import requests
from scipy.spatial import cKDTree
from shapely.geometry import Point

from avm import config

URL_WFS = "https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs"
URL_WMS = "https://wms.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wms"
CRS = "EPSG:31983"
CABECALHO = {"User-Agent": "AVM-didatico-IBAPE/1.0"}
PASTA = config.PASTA_CACHE / "geosampa"

# nome curto -> camada do GeoSampa, campo para ordenar a paginação, campos guardados
CAMADAS = {
    "zoneamento": dict(camada="perimetro_zona_lei_18081_24", ordem="cd_identificador",
                       campos=["cd_zoneamento_perimetro", "tx_zoneamento_perimetro"],
                       rotulo="Zoneamento vigente (Lei 18.081/2024)"),
    "macroarea": dict(camada="pde_macroarea_lei_18209", ordem="cd_identificador_pde_macroarea_lei_18209",
                      campos=["nm_macroarea", "sg_macroarea"], rotulo="Macroárea do PDE (Lei 18.209/2024)"),
    "distrito": dict(camada="distrito_municipal", ordem="cd_identificador_distrito",
                     campos=["nm_distrito_municipal", "nm_regiao_05"], rotulo="Distrito municipal"),
    "eixo": dict(camada="eixo_ativado_decreto", ordem="cd_identificador",
                 campos=["nm_eixo_ativado_decreto", "tx_decreto"], rotulo="Eixos de estruturação ativados"),
    "operacao_urbana": dict(camada="operacao_urbana", ordem="cd_identificador_operacao_urbana",
                            campos=["nm_operacao_urbana", "sg_operacao_urbana"], rotulo="Operação urbana"),
    "risco_geologico": dict(camada="area_risco_geologico", ordem="cd_identificador",
                            campos=["tx_grau_de_risco_geologico", "tx_tipo_processo_geologico"],
                            rotulo="Áreas de risco geológico (IPT)"),
    "alagamento": dict(camada="risco_ocorrencia_alagamento", ordem="cd_identificador",
                       campos=["dt_ocorrencia", "nm_distrito"], rotulo="Ocorrências de alagamento (pontos)"),
    "geotecnica": dict(camada="carta_geotecnica", ordem="cd_identificador_carta_geotecnica",
                       campos=["tx_unidade_geotecnica", "tx_aptidao_geotecnica_urbanizacao"],
                       rotulo="Carta geotécnica 2024"),
    "censo": dict(camada="densidade_demografica", ordem="cd_identificador",
                  campos=["qt_habitante_hectare", "cd_indice_vulnerabilidade_social", "an_censo_demografico"],
                  rotulo="Setores censitários (densidade e vulnerabilidade)"),
    "parques": dict(camada="pde_parque_municipal", ordem="cd_identificador",
                    campos=["nm_parque", "tx_tipo_situacao_projeto"], rotulo="Parques municipais"),
}

# Camadas WMS para ligar/desligar no mapa do app
CAMADAS_WMS = {
    "Zoneamento 2024": "geoportal:perimetro_zona_lei_18081_24",
    "Macroáreas (PDE)": "geoportal:pde_macroarea_lei_18209",
    "Eixos ativados": "geoportal:eixo_ativado_decreto",
    "Operações urbanas": "geoportal:operacao_urbana",
    "Risco geológico": "geoportal:area_risco_geologico",
    "Lotes": "geoportal:lote_cidadao",
}


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------
def _get(params, tentativas=4):
    for i in range(tentativas):
        try:
            r = requests.get(URL_WFS, params=params, headers=CABECALHO, timeout=300)
            r.raise_for_status()
            return r.json()
        except Exception:
            if i == tentativas - 1:
                raise
            time.sleep(3 * (i + 1))


def baixar_camada(nome, por_pagina=5000, log=print):
    """Baixa a camada inteira (paginando com count/startIndex) e grava o GPKG."""
    info = CAMADAS[nome]
    partes, inicio = [], 0
    while True:
        j = _get({"service": "WFS", "version": "2.0.0", "request": "GetFeature",
                  "typeNames": f"geoportal:{info['camada']}", "outputFormat": "application/json",
                  "count": por_pagina, "startIndex": inicio, "sortBy": info["ordem"]})
        feicoes = j.get("features", [])
        if not feicoes:
            break
        partes.append(gpd.GeoDataFrame.from_features(feicoes, crs=CRS))
        inicio += len(feicoes)
        log(f"    {nome}: {inicio:,} de {j.get('numberMatched', '?')}".replace(",", "."))
        if len(feicoes) < por_pagina:
            break
    gdf = pd.concat(partes, ignore_index=True)
    gdf = gpd.GeoDataFrame(gdf[[c for c in info["campos"] if c in gdf.columns] + ["geometry"]],
                           geometry="geometry", crs=CRS)
    if gdf.geom_type.isin(["Polygon", "MultiPolygon"]).any():
        gdf["geometry"] = gdf.geometry.make_valid()
    PASTA.mkdir(parents=True, exist_ok=True)
    gdf.to_file(PASTA / f"{nome}.gpkg", driver="GPKG")
    return gdf


def carregar_camada(nome):
    return gpd.read_file(PASTA / f"{nome}.gpkg")


def camadas_disponiveis():
    return [n for n in CAMADAS if (PASTA / f"{n}.gpkg").exists()]


# ---------------------------------------------------------------------------
# Atributos urbanísticos para muitos pontos (junção espacial)
# ---------------------------------------------------------------------------
def familia_zona(sigla):
    """Agrupa as siglas do zoneamento em famílias (para relatórios e modelos)."""
    if not isinstance(sigla, str) or not sigla:
        return "sem zona"
    s = sigla.upper()
    for prefixo, familia in [("ZEIS", "ZEIS"), ("ZEUP", "ZEU (eixo)"), ("ZEU", "ZEU (eixo)"),
                             ("ZEMP", "ZEM (eixo previsto)"), ("ZEM", "ZEM (eixo previsto)"),
                             ("ZMIS", "ZMIS (mista de interesse social)"),
                             ("ZPDS", "ZPDS (preservação e desenvolvimento sustentável)"),
                             ("ZCOR", "ZCOR (corredor)"), ("ZER", "ZER (exclusivamente residencial)"),
                             ("ZPR", "ZPR (predominantemente residencial)"), ("ZC", "ZC (centralidade)"),
                             ("ZM", "ZM (mista)"), ("ZDE", "ZDE/ZPI (industrial)"),
                             ("ZPI", "ZDE/ZPI (industrial)"), ("ZEPAM", "ZEPAM/ZEP (ambiental)"),
                             ("ZEP", "ZEPAM/ZEP (ambiental)"), ("ZOE", "ZOE (ocupação especial)")]:
        if s.startswith(prefixo):
            return familia
    return "outras"


def classe_aptidao(texto):
    """Resume o texto da carta geotécnica em alta / média / baixa aptidão."""
    if not isinstance(texto, str):
        return "sem dado"
    t = texto.lower()
    if "inapta" in t or "baixa aptid" in t:
        return "baixa ou inapta"
    if "alta aptid" in t:
        return "alta"
    if "média" in t or "media" in t:
        return "média"
    return "sem dado"


def _dentro(pontos, camada, campos):
    """Atributos do polígono que contém cada ponto (NaN se nenhum)."""
    j = gpd.sjoin(pontos, camada[campos + ["geometry"]], how="left", predicate="within")
    j = j[~j.index.duplicated(keep="first")]
    return j[campos]


ZONAS_NAO_LOTE = ("Praça/Canteiro", "VETADO", "Z99_INDEFINIDO")
DIST_MAX_ZONA_M = 50


def _zona(pontos, zoneamento):
    """Sigla da zona de cada ponto. Praças, canteiros e vias não são zona de
    lote: se o ponto cair neles (ou na rua), usa a zona mais próxima a até
    50 m. Devolve (sigla, distância em m; 0 = dentro)."""
    zonas = zoneamento[~zoneamento["cd_zoneamento_perimetro"].isin(ZONAS_NAO_LOTE)]
    dentro = _dentro(pontos, zonas, ["cd_zoneamento_perimetro"])["cd_zoneamento_perimetro"]
    dist = pd.Series(np.where(dentro.notna(), 0.0, np.nan), index=pontos.index)
    faltam = dentro.isna()
    if faltam.any():
        j = gpd.sjoin_nearest(pontos[faltam], zonas[["cd_zoneamento_perimetro", "geometry"]], how="left",
                              max_distance=DIST_MAX_ZONA_M, distance_col="d")
        j = j[~j.index.duplicated(keep="first")]
        dentro.loc[j.index] = j["cd_zoneamento_perimetro"]
        dist.loc[j.index] = j["d"]
    return dentro.fillna("sem zona").astype(str), dist


def _distancia(pontos, camada):
    """Distância (m) de cada ponto à feição mais próxima da camada."""
    if camada.geom_type.isin(["Point"]).all():
        arvore = cKDTree(np.c_[camada.geometry.x, camada.geometry.y])
        d, _ = arvore.query(np.c_[pontos.geometry.x, pontos.geometry.y])
        return pd.Series(d, index=pontos.index)
    j = gpd.sjoin_nearest(pontos, camada[["geometry"]], how="left", distance_col="d")
    return j[~j.index.duplicated(keep="first")]["d"]


def atributos_urbanisticos(xy, camadas=None):
    """Para um DataFrame com x_utm, y_utm devolve as variáveis urbanísticas."""
    camadas = camadas or {n: carregar_camada(n) for n in camadas_disponiveis()}
    pontos = gpd.GeoDataFrame(index=xy.index, geometry=gpd.points_from_xy(xy["x_utm"], xy["y_utm"]), crs=CRS)
    out = pd.DataFrame(index=xy.index)
    if "zoneamento" in camadas:
        zona, dist = _zona(pontos, camadas["zoneamento"])
        out["zona"], out["zona_dist_m"] = zona, dist
        out["zona_familia"] = out["zona"].map(familia_zona)
    if "macroarea" in camadas:
        out["macroarea"] = _dentro(pontos, camadas["macroarea"], ["sg_macroarea"])["sg_macroarea"].fillna("fora").astype(str)
    if "distrito" in camadas:
        d = _dentro(pontos, camadas["distrito"], ["nm_distrito_municipal", "nm_regiao_05"])
        out["distrito"] = d["nm_distrito_municipal"].fillna("—").astype(str)
        out["regiao"] = d["nm_regiao_05"].fillna("—").astype(str)
    if "eixo" in camadas:
        out["em_eixo"] = _dentro(pontos, camadas["eixo"], ["nm_eixo_ativado_decreto"])["nm_eixo_ativado_decreto"].notna().astype(int)
    if "operacao_urbana" in camadas:
        out["operacao_urbana"] = _dentro(pontos, camadas["operacao_urbana"], ["sg_operacao_urbana"])["sg_operacao_urbana"].fillna("fora").astype(str)
    if "risco_geologico" in camadas:
        out["em_risco_geologico"] = _dentro(pontos, camadas["risco_geologico"], ["tx_grau_de_risco_geologico"])["tx_grau_de_risco_geologico"].notna().astype(int)
    if "alagamento" in camadas:
        out["dist_alagamento_m"] = _distancia(pontos, camadas["alagamento"]).to_numpy()
    if "geotecnica" in camadas:
        texto = _dentro(pontos, camadas["geotecnica"], ["tx_aptidao_geotecnica_urbanizacao"])["tx_aptidao_geotecnica_urbanizacao"]
        out["aptidao_geotecnica"] = texto.map(classe_aptidao)
    if "censo" in camadas:
        c = _dentro(pontos, camadas["censo"], ["qt_habitante_hectare", "cd_indice_vulnerabilidade_social"])
        out["densidade_hab_ha"] = pd.to_numeric(c["qt_habitante_hectare"], errors="coerce")
        out["ivs"] = pd.to_numeric(c["cd_indice_vulnerabilidade_social"], errors="coerce")
    if "parques" in camadas:
        out["dist_parque_m"] = _distancia(pontos, camadas["parques"]).to_numpy()
    return out


# ---------------------------------------------------------------------------
# Ficha urbanística de um ponto (para o app)
# ---------------------------------------------------------------------------
def ficha_urbanistica(x, y, camadas):
    """Dicionário legível com o que o GeoSampa diz sobre o ponto."""
    xy = pd.DataFrame({"x_utm": [x], "y_utm": [y]})
    a = atributos_urbanisticos(xy, camadas).iloc[0]
    ponto = gpd.GeoDataFrame(geometry=[Point(x, y)], crs=CRS)
    ficha = {}
    if "zoneamento" in camadas:
        texto = f"{a['zona']} — {a['zona_familia']}"
        if pd.notna(a["zona_dist_m"]) and a["zona_dist_m"] > 0:
            texto += f" (zona mais próxima, a {a['zona_dist_m']:.0f} m: o ponto está na via ou numa praça)"
        ficha["Zona (Lei 18.081/2024)"] = texto
    if "macroarea" in camadas:
        m = _dentro(ponto, camadas["macroarea"], ["nm_macroarea"]).iloc[0]["nm_macroarea"]
        ficha["Macroárea (PDE)"] = m if isinstance(m, str) else "—"
    if "distrito" in camadas:
        ficha["Distrito / região"] = f"{a['distrito']} / {a['regiao']}"
    if "eixo" in camadas:
        ficha["Eixo de estruturação ativado"] = "sim" if a["em_eixo"] else "não"
    if "operacao_urbana" in camadas:
        ficha["Operação urbana"] = a["operacao_urbana"] if a["operacao_urbana"] != "fora" else "não"
    if "risco_geologico" in camadas:
        ficha["Área de risco geológico"] = "sim" if a["em_risco_geologico"] else "não"
    if "alagamento" in camadas:
        ficha["Ocorrência de alagamento mais próxima"] = f"{a['dist_alagamento_m']:,.0f} m".replace(",", ".")
    if "geotecnica" in camadas:
        ficha["Aptidão geotécnica"] = a["aptidao_geotecnica"]
    if "censo" in camadas:
        ficha["Densidade (setor censitário)"] = f"{a['densidade_hab_ha']:,.0f} hab/ha".replace(",", ".") \
            if pd.notna(a["densidade_hab_ha"]) else "—"
        ficha["Índice de vulnerabilidade social"] = f"{a['ivs']:.0f}".replace(".", ",") if pd.notna(a["ivs"]) else "—"
    if "parques" in camadas:
        ficha["Parque municipal mais próximo"] = f"{a['dist_parque_m']:,.0f} m".replace(",", ".")
    return ficha


# ---------------------------------------------------------------------------
# Cadastro de lotes (consulta ao vivo)
# ---------------------------------------------------------------------------
def buscar_lote(sql):
    """Procura o lote do SQL no lote_cidadao (ao vivo). Devolve dict com
    centro (x, y), endereço e áreas, ou None. Unidades de condomínio têm SQL
    próprio que não corresponde a um polígono de lote: aí devolve None."""
    setor, quadra, lote = sql[:3], sql[3:6], sql[6:10]
    j = _get({"service": "WFS", "version": "2.0.0", "request": "GetFeature",
              "typeNames": "geoportal:lote_cidadao", "outputFormat": "application/json", "count": 5,
              "CQL_FILTER": f"cd_setor_fiscal='{setor}' AND cd_quadra_fiscal='{quadra}' AND cd_lote='{lote}'"},
             tentativas=2)
    feicoes = j.get("features", [])
    if not feicoes:
        return None
    g = gpd.GeoDataFrame.from_features(feicoes, crs=CRS)
    p = g.iloc[0]
    centro = g.geometry.union_all().representative_point()
    return {"x_utm": float(centro.x), "y_utm": float(centro.y),
            "endereco": f"{p.get('nm_logradouro_completo', '')}, {p.get('cd_numero_porta', '')}",
            "area_terreno": pd.to_numeric(p.get("qt_area_terreno"), errors="coerce"),
            "area_construida": pd.to_numeric(p.get("qt_area_construida"), errors="coerce"),
            "uso": p.get("dc_tipo_uso_imovel")}
