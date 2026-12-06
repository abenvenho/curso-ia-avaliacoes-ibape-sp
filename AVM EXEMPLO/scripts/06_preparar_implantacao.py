"""
ETAPA 6 — Pacote para publicar o app na nuvem (Streamlit Community Cloud).

Monta a pasta `implantacao/` com SÓ o que o app precisa para rodar, enxuto e
SEM dados que identifiquem a unidade:
  - vendas 2025–2026 sem SQL, sem número da unidade (complemento), sem
    financiamento, sem valor venal; só as colunas usadas pelo app;
  - modelos treinados, mapas e tabelas da validação;
  - setores fiscais e centros das quadras (localizador leve) e camadas do
    GeoSampa com geometria simplificada (1 a 10 m), só com os campos usados;
  - estações de metrô e trem.
O app usa este pacote automaticamente quando a pasta `cache/` não existe
(é o caso da nuvem). No computador do professor nada muda.

[DECISÃO DO USUÁRIO, 19/11/2026] App público, sem número da unidade e sem SQL.

Como rodar (depois das etapas 01 a 05):
    ~/.venvs/avm-ibape/bin/python scripts/06_preparar_implantacao.py
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import geopandas as gpd
import pandas as pd

from avm import config, geosampa

DESTINO = config.RAIZ / "implantacao"

# Colunas das vendas que o app usa (nada de SQL, complemento, financiamento ou valor venal)
COLUNAS_VENDAS = [
    "origem", "property_type", "street_name", "street_number", "building_group", "transaction_date",
    "month_index", "t", "x_utm", "y_utm", "lat", "lon", "built_area_m2", "reference_area_m2",
    "lot_area_m2", "undivided_share", "frontage_m", "age_years", "dist_station_m",
    "iptu_standard_code", "iptu_use_code", "building_class_digit", "finish_grade", "fiscal_sector",
    "setor", "padrao", "uso", "faixa_padrao", "declared_price_brl", "y", "ln_area", "ln_terreno",
    "ln_testada", "em_condominio", "idade", "idade2", "ln_dist_estacao", "x_rot45", "y_rot45",
    "andar", "andar_ausente", "andar_metodo",
]
PROIBIDAS = ["cadastral_key_sql", "address_unit"]

# Camadas do GeoSampa: campos usados pela ficha urbanística e tolerância de simplificação (m)
CAMADAS_ENXUTAS = {
    "zoneamento": (["cd_zoneamento_perimetro"], 1.0),
    "macroarea": (["nm_macroarea", "sg_macroarea"], 2.0),
    "distrito": (["nm_distrito_municipal", "nm_regiao_05"], 5.0),
    "eixo": (["nm_eixo_ativado_decreto"], 1.0),
    "operacao_urbana": (["nm_operacao_urbana", "sg_operacao_urbana"], 2.0),
    "risco_geologico": (["tx_grau_de_risco_geologico"], 1.0),
    "alagamento": (["dt_ocorrencia"], 0.0),
    "geotecnica": (["tx_aptidao_geotecnica_urbanizacao"], 10.0),
    "censo": (["qt_habitante_hectare", "cd_indice_vulnerabilidade_social"], 2.0),
    "parques": (["nm_parque"], 2.0),
}


def mb(caminho):
    if caminho.is_dir():
        return sum(p.stat().st_size for p in caminho.rglob("*") if p.is_file()) / 1e6
    return caminho.stat().st_size / 1e6


def vendas():
    partes = [pd.read_parquet(config.PASTA_CACHE / f"dados_{n}.parquet") for n in ("treino", "teste")]
    pasta = DESTINO / "cache"
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, df in zip(("treino", "teste"), partes):
        enxuto = df[COLUNAS_VENDAS].copy()
        assert not set(PROIBIDAS) & set(enxuto.columns)
        enxuto.to_parquet(pasta / f"dados_{nome}.parquet", compression="zstd")
    shutil.copy2(config.PASTA_CACHE / "geosampa_atributos.parquet", pasta / "geosampa_atributos.parquet")


def modelos_e_mapas():
    shutil.copytree(config.PASTA_MODELOS, DESTINO / "modelos_treinados", dirs_exist_ok=True)
    shutil.copytree(config.PASTA_CACHE / "mapas", DESTINO / "cache" / "mapas", dirs_exist_ok=True)


def camadas_geosampa():
    pasta = DESTINO / "cache" / "geosampa"
    pasta.mkdir(parents=True, exist_ok=True)
    for nome, (campos, tolerancia) in CAMADAS_ENXUTAS.items():
        g = geosampa.carregar_camada(nome)
        g = g[campos + ["geometry"]]
        if tolerancia > 0:
            g["geometry"] = g.geometry.simplify(tolerancia)
        g.to_file(pasta / f"{nome}.gpkg", driver="GPKG")


def quadras_e_estacoes():
    """Versão leve do localizador: polígonos de SETOR (quadras unidas; as ruas
    entre elas são fechadas com abertura/fechamento de 20 m) e o CENTRO de cada
    quadra. Ocupa ~1/10 da memória das 64 mil quadras."""
    pasta = DESTINO / "dados"
    pasta.mkdir(parents=True, exist_ok=True)
    partes = [gpd.read_file(config.PASTA_DADOS / f"quadra_fiscal_p{i}.gpkg", layer="quadra_fiscal")
              for i in (1, 2, 3)]
    q = gpd.GeoDataFrame(pd.concat(partes, ignore_index=True), geometry="geometry")
    q["setor"] = q["cd_setor_fiscal"].astype(str)
    q["quadra"] = q["setor"] + q["cd_quadra_fiscal"].astype(str)
    setores = q[["setor", "geometry"]].dissolve("setor").reset_index()
    setores["geometry"] = setores.geometry.buffer(20).buffer(-20).simplify(2)
    setores.to_parquet(pasta / "setores.parquet", compression="zstd")
    centro = q.geometry.representative_point()
    pd.DataFrame({"quadra": q["quadra"], "setor": q["setor"], "x": centro.x, "y": centro.y}).to_parquet(
        pasta / "quadras_centros.parquet", compression="zstd")
    for arquivo in ("estacao_metro.geojson", "estacao_trem.geojson"):
        shutil.copy2(config.PASTA_DADOS / arquivo, pasta / arquivo)


def main():
    if DESTINO.exists():
        shutil.rmtree(DESTINO)
    print("Vendas (sem SQL e sem complemento)...")
    vendas()
    print("Modelos e mapas...")
    modelos_e_mapas()
    print("Camadas do GeoSampa simplificadas...")
    camadas_geosampa()
    print("Setores fiscais, centros das quadras e estações...")
    quadras_e_estacoes()
    (DESTINO / "LEIA-ME.txt").write_text(
        "Pacote gerado por scripts/06_preparar_implantacao.py para publicar o app na nuvem.\n"
        "Não editar à mão. Sem SQL e sem número da unidade (decisão do usuário, 19/11/2026).\n",
        encoding="utf-8")
    maiores = sorted(((mb(p), p.relative_to(DESTINO)) for p in DESTINO.rglob("*") if p.is_file()),
                     reverse=True)[:5]
    print(f"Pacote: {mb(DESTINO):.0f} MB em {DESTINO.relative_to(config.RAIZ)}/")
    for tamanho, caminho in maiores:
        print(f"  {tamanho:6.1f} MB  {caminho}")


if __name__ == "__main__":
    main()
