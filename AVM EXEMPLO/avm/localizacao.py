"""
Localização de um imóvel novo: coordenadas, setor fiscal, quadra e distância
à estação de metrô/trem mais próxima.

Os modelos precisam, para um ponto qualquer da cidade:
  - x, y em UTM (EPSG:31983, SIRGAS 2000 / UTM 23S);
  - o setor fiscal (efeito fixo do linear B e categoria do CatBoost);
  - a distância à estação mais próxima (metrô + trem, como nos dados).

O setor e a quadra vêm das quadras fiscais do GeoSampa (pasta DADOS, só
leitura): ponto dentro do polígono ou, se cair na rua, a quadra mais próxima.
"""
import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import Transformer
from scipy.spatial import cKDTree
from shapely.geometry import Point

from avm import config

CRS_UTM = "EPSG:31983"
CRS_GEO = "EPSG:4326"
_PARA_UTM = Transformer.from_crs(CRS_GEO, CRS_UTM, always_xy=True)
_PARA_GEO = Transformer.from_crs(CRS_UTM, CRS_GEO, always_xy=True)


def lonlat_para_utm(lon, lat):
    return _PARA_UTM.transform(lon, lat)


def utm_para_lonlat(x, y):
    return _PARA_GEO.transform(x, y)


class Localizador:
    """Carrega as quadras fiscais e as estações uma vez e responde consultas."""

    MAX_DIST_QUADRA_M = 300   # além disso o ponto é considerado fora da área urbana mapeada

    def __init__(self):
        # Versão LEVE (app na nuvem, pacote do script 06): 309 polígonos de setor
        # + tabela com o centro de cada quadra. Versão COMPLETA: as 64 mil quadras.
        setores = config.PASTA_DADOS / "setores.parquet"
        self.leve = setores.exists()
        if self.leve:
            self.setores = gpd.read_parquet(setores)
            self.setores.sindex
            self.centros = pd.read_parquet(config.PASTA_DADOS / "quadras_centros.parquet")
            self._arvore_quadras = cKDTree(self.centros[["x", "y"]].to_numpy())
        else:
            partes = [gpd.read_file(config.PASTA_DADOS / f"quadra_fiscal_p{i}.gpkg", layer="quadra_fiscal")
                      for i in (1, 2, 3)]
            quadras = pd.concat(partes, ignore_index=True)
            quadras["setor"] = quadras["cd_setor_fiscal"].astype(str)
            quadras["quadra"] = quadras["setor"] + quadras["cd_quadra_fiscal"].astype(str)
            self.quadras = gpd.GeoDataFrame(quadras[["setor", "quadra", "geometry"]], crs=CRS_UTM)
            self.quadras.sindex   # constrói o índice espacial

        estacoes = []
        for arquivo, tipo in (("estacao_metro.geojson", "metrô"), ("estacao_trem.geojson", "trem")):
            e = gpd.read_file(config.PASTA_DADOS / arquivo).to_crs(CRS_UTM)
            estacoes.append(pd.DataFrame({"nome": e["nm_estacao_metro_trem"], "tipo": tipo,
                                          "x": e.geometry.x, "y": e.geometry.y}))
        self.estacoes = pd.concat(estacoes, ignore_index=True)
        self._arvore_estacoes = cKDTree(self.estacoes[["x", "y"]].to_numpy())

    def estacao_mais_proxima(self, x, y):
        dist, i = self._arvore_estacoes.query([x, y])
        e = self.estacoes.iloc[int(i)]
        return float(dist), f"{e['nome']} ({e['tipo']})"

    def quadra_do_ponto(self, x, y):
        """(setor, quadra, distância até a área mapeada em m). Dentro = distância 0."""
        ponto = gpd.GeoDataFrame(geometry=[Point(x, y)], crs=CRS_UTM)
        if not self.leve:
            linha = gpd.sjoin_nearest(ponto, self.quadras, how="left", distance_col="dist").iloc[0]
            return str(linha["setor"]), str(linha["quadra"]), float(linha["dist"])
        linha = gpd.sjoin_nearest(ponto, self.setores, how="left", distance_col="dist").iloc[0]
        setor = str(linha["setor"])
        _, idx = self._arvore_quadras.query([x, y], k=10)
        candidatas = self.centros.iloc[idx]
        mesmas = candidatas[candidatas["setor"] == setor]
        quadra = (mesmas if not mesmas.empty else candidatas).iloc[0]["quadra"]
        return setor, str(quadra), float(linha["dist"])

    def centroide_quadra(self, chave_quadra):
        """Centro (x, y) da quadra 'SSSQQQ' (6 primeiros dígitos do SQL), ou None."""
        if self.leve:
            q = self.centros[self.centros["quadra"] == chave_quadra]
            return None if q.empty else (float(q["x"].mean()), float(q["y"].mean()))
        q = self.quadras[self.quadras["quadra"] == chave_quadra]
        if q.empty:
            return None
        c = q.geometry.union_all().centroid
        return float(c.x), float(c.y)

    def localizar(self, lon=None, lat=None, x=None, y=None):
        """Tudo o que os modelos precisam saber sobre o lugar."""
        if x is None:
            x, y = lonlat_para_utm(lon, lat)
        else:
            lon, lat = utm_para_lonlat(x, y)
        setor, quadra, dist_quadra = self.quadra_do_ponto(x, y)
        dist_estacao, estacao = self.estacao_mais_proxima(x, y)
        return {"lon": float(lon), "lat": float(lat), "x_utm": float(x), "y_utm": float(y),
                "setor": setor, "quadra": quadra, "quadra_aproximada": self.leve,
                "dist_quadra_m": dist_quadra,
                "fora_da_area": dist_quadra > self.MAX_DIST_QUADRA_M,
                "dist_estacao_m": max(dist_estacao, 1.0), "estacao": estacao}


def normalizar_sql(texto):
    """Mantém só os dígitos e completa com zeros à esquerda até 11."""
    digitos = "".join(ch for ch in str(texto) if ch.isdigit())
    return digitos.zfill(11) if digitos else ""
