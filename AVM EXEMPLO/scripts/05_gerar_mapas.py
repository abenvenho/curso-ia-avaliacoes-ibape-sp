"""
ETAPA 5 — Mapas de valor (pré-calculados; o app só lê).

Para cada tipologia:
  (a) OBSERVADO: mediana do R$/m² das vendas (2025 e 2026) por hexágono H3
      (resolução 8, ≈ 0,74 km², só hexágonos com 10 ou mais vendas) e por
      setor fiscal (quadras dissolvidas por setor).
  (b) MODELADO — "planta genérica de valores" do modelo: o imóvel paradigma
      (config.PARADIGMAS) avaliado pelo ensemble no centro de CADA quadra
      fiscal. Quadras sem nenhuma venda da tipologia a até 1 km ficam de fora
      (seria extrapolação).
  (c) RESÍDUOS do ensemble: mediana de (previsto / preço − 1) por hexágono,
      com as previsões FORA DO FOLD da grade de 1 km (sub ou superavaliação
      sistemática numa região).
Grava cache/mapas/*.geojson (WGS84, para o folium) e as figuras
relatorios/figuras/pgv_<tipologia>.png (quadra a quadra).

Como rodar (depois das etapas 01 a 03):
    ~/.venvs/avm-ibape/bin/python scripts/05_gerar_mapas.py
"""
import contextlib
import io
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

import geopandas as gpd
import h3
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree
from shapely.geometry import Polygon

from avm import config
from avm.avaliacao import carregar_modelos, montar_imoveis
from avm.localizacao import CRS_GEO, CRS_UTM, Localizador

PASTA = config.PASTA_CACHE / "mapas"
FIGURAS = config.PASTA_RELATORIOS / "figuras"


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def hexagono(celula):
    """Polígono (lon, lat) da célula H3."""
    return Polygon([(lon, lat) for lat, lon in h3.cell_to_boundary(celula)])


def por_hexagono(lat, lon, valores, minimo, nome_valor):
    """Mediana de `valores` por hexágono H3 (só células com `minimo` pontos ou mais)."""
    celulas = [h3.latlng_to_cell(a, o, config.RESOLUCAO_H3) for a, o in zip(lat, lon)]
    t = pd.DataFrame({"h3": celulas, "v": np.asarray(valores)}).groupby("h3")["v"].agg(["size", "median"])
    t = t[t["size"] >= minimo].reset_index()
    t.columns = ["h3", "n", nome_valor]
    return gpd.GeoDataFrame(t, geometry=[hexagono(c) for c in t["h3"]], crs=CRS_GEO)


def gravar(gdf, nome):
    PASTA.mkdir(parents=True, exist_ok=True)
    gdf.to_file(PASTA / f"{nome}.geojson", driver="GeoJSON")


def quadras_e_setores():
    partes = [gpd.read_file(config.PASTA_DADOS / f"quadra_fiscal_p{i}.gpkg") for i in (1, 2, 3)]
    q = pd.concat(partes, ignore_index=True)
    q = gpd.GeoDataFrame(q, geometry="geometry", crs=CRS_UTM)
    q["setor"] = q["cd_setor_fiscal"].astype(str)
    setores = q[["setor", "geometry"]].dissolve("setor").reset_index()
    # ao juntar as quadras, as ruas viram buracos; abrir e fechar 20 m os elimina
    setores["geometry"] = setores.geometry.buffer(20).buffer(-20).simplify(30)
    fiscais = q[q["cd_tipo_quadra"] == "F"].copy()     # quadras fiscais (sem praças, áreas públicas, rural)
    return fiscais, setores


def planta_generica(tip, quadras, loc, base_tipologia):
    """Paradigma avaliado no centro de cada quadra fiscal."""
    centros = quadras.geometry.representative_point()
    locais = pd.DataFrame({"x_utm": centros.x.to_numpy(), "y_utm": centros.y.to_numpy(),
                           "setor": quadras["setor"].to_numpy()})
    dist_est, _ = loc._arvore_estacoes.query(locais[["x_utm", "y_utm"]].to_numpy())
    locais["dist_estacao_m"] = np.maximum(dist_est, 1.0)
    # domínio dos dados: alguma venda da tipologia a até 1 km
    d_venda, _ = cKDTree(base_tipologia[["x_utm", "y_utm"]].to_numpy()).query(locais[["x_utm", "y_utm"]].to_numpy())
    locais["no_dominio"] = d_venda <= config.DIST_MAX_EXTRAPOLACAO_M
    conjunto, extras = carregar_modelos(tip)
    imoveis = montar_imoveis(tip, locais, config.PARADIGMAS[tip])
    with contextlib.redirect_stdout(io.StringIO()):
        prev = conjunto.predict(imoveis)
    locais["vu_modelo"] = np.exp(extras["pesos"].predict(prev))
    return locais


def figura_pgv(tip, quadras, locais, setores):
    fig, ax = plt.subplots(figsize=(7, 8))
    setores.boundary.plot(ax=ax, color="#bbbbbb", linewidth=0.2)
    q = quadras.assign(vu=locais["vu_modelo"].to_numpy(), dom=locais["no_dominio"].to_numpy())
    q[~q["dom"]].plot(ax=ax, color="#eeeeee", linewidth=0)
    lim = np.nanquantile(q.loc[q["dom"], "vu"], [0.02, 0.98])
    q[q["dom"]].plot(ax=ax, column="vu", cmap="viridis", vmin=lim[0], vmax=lim[1], linewidth=0,
                     legend=True, legend_kwds={"label": "R$/m² (área IPTU)", "shrink": 0.6})
    ax.set_axis_off()
    ax.set_title(f"Planta genérica do modelo — {config.NOME_TIPOLOGIA[tip]}\n"
                 f"{config.DESCRICAO_PARADIGMA[tip]}", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIGURAS / f"pgv_{tip}.png", dpi=130)
    plt.close(fig)


def main():
    FIGURAS.mkdir(parents=True, exist_ok=True)
    log("Quadras fiscais e setores")
    quadras, setores_utm = quadras_e_setores()
    loc = Localizador()
    vendas = pd.concat([pd.read_parquet(config.PASTA_CACHE / "dados_treino.parquet"),
                        pd.read_parquet(config.PASTA_CACHE / "dados_teste.parquet")], ignore_index=True)
    vendas["vu"] = vendas["declared_price_brl"] / vendas["reference_area_m2"]
    setores = setores_utm.copy()

    for tip in config.TIPOLOGIAS:
        nome = config.NOME_TIPOLOGIA[tip]
        v = vendas[vendas.property_type == tip]
        log(f"{nome}: observado")
        gravar(por_hexagono(v["lat"], v["lon"], v["vu"], config.MIN_VENDAS_HEXAGONO, "vu_mediana"),
               f"observado_h3_{tip}")
        por_setor = v.groupby("setor")["vu"].agg(["size", "median"])
        setores[f"obs_n_{tip}"] = setores["setor"].map(por_setor["size"]).fillna(0).astype(int)
        setores[f"obs_vu_{tip}"] = setores["setor"].map(por_setor["median"]).where(setores[f"obs_n_{tip}"] >= 10)

        log(f"{nome}: planta genérica (paradigma em {len(quadras):,} quadras)".replace(",", "."))
        base = v[v.origem == "treino"]
        locais = planta_generica(tip, quadras, loc, base)
        figura_pgv(tip, quadras, locais, setores_utm)
        dom = locais[locais["no_dominio"]]
        lon, lat = loc_lonlat(dom)
        gravar(por_hexagono(lat, lon, dom["vu_modelo"], 1, "vu_modelo"), f"modelo_h3_{tip}")
        pgv_setor = dom.groupby("setor")["vu_modelo"].median()
        setores[f"pgv_vu_{tip}"] = setores["setor"].map(pgv_setor)

        log(f"{nome}: resíduos fora do fold")
        oof = pd.read_parquet(config.PASTA_CACHE / f"oof_grade_1km_{tip}.parquet")
        pesos = joblib.load(config.PASTA_MODELOS / tip / "ensemble_e_intervalos.joblib")["pesos"]
        y_ens = pesos.predict(oof)
        razao = np.exp(y_ens - oof["y"].to_numpy()) - 1          # previsto/preço − 1
        lon_o, lat_o = loc_lonlat(oof)
        gravar(por_hexagono(lat_o, lon_o, razao, config.MIN_VENDAS_HEXAGONO, "residuo"),
               f"residuo_h3_{tip}")
        # o OOF está na mesma ordem das vendas de 2025 da tipologia
        assert len(base) == len(oof) and (base["x_utm"].to_numpy() == oof["x_utm"].to_numpy()).all()
        res_setor = pd.Series(razao).groupby(base["setor"].to_numpy()).median()
        setores[f"res_{tip}"] = setores["setor"].map(res_setor)

    gravar(setores.to_crs(CRS_GEO), "setores")
    log("Mapas gravados em cache/mapas/ e figuras em relatorios/figuras/pgv_*.png")


def loc_lonlat(df):
    from avm.localizacao import utm_para_lonlat
    lon, lat = utm_para_lonlat(df["x_utm"].to_numpy(), df["y_utm"].to_numpy())
    return np.asarray(lon), np.asarray(lat)


if __name__ == "__main__":
    main()
