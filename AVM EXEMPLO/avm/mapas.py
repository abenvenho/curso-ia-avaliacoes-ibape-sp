"""
Mapas com folium (exibidos no app por streamlit-folium).

Bases: OpenStreetMap e imagem de satélite Esri World Imagery. Camadas do
GeoSampa por WMS (imagens servidas pela Prefeitura, ligáveis no controle de
camadas). Mapas de calor (choropleth) com legenda em R$/m².
"""
import branca.colormap as cm
import folium
import numpy as np

from avm import exportar, geosampa

CENTRO_SP = (-23.55, -46.63)
ESRI = ("https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}")


def mapa_base(lat=CENTRO_SP[0], lon=CENTRO_SP[1], zoom=12):
    m = folium.Map(location=[lat, lon], zoom_start=zoom, tiles=None, control_scale=True)
    folium.TileLayer("OpenStreetMap", name="Mapa (OpenStreetMap)", show=True).add_to(m)
    folium.TileLayer(ESRI, attr="Esri World Imagery", name="Satélite (Esri)", show=False).add_to(m)
    return m


def popup_links(titulo, lat, lon, linhas=()):
    corpo = "<br>".join(linhas)
    return folium.Popup(
        f"<b>{titulo}</b><br>{corpo}<br>"
        f"<a href='{exportar.link_google_maps(lat, lon)}' target='_blank'>Google Maps</a> · "
        f"<a href='{exportar.link_street_view(lat, lon)}' target='_blank'>Street View</a>",
        max_width=320)


def adicionar_avaliando(m, lat, lon, linhas=()):
    folium.Marker([lat, lon], popup=popup_links("Avaliando", lat, lon, linhas),
                  tooltip="Avaliando", icon=folium.Icon(color="red", icon="home")).add_to(m)


def adicionar_numerados(m, pontos, cor="#1f5fbf", nome_camada="Comparáveis"):
    """pontos: lista de dicts com lat, lon, titulo, linhas (texto do popup)."""
    grupo = folium.FeatureGroup(name=nome_camada)
    pontos = _espalhar_coincidentes(pontos)
    for i, p in enumerate(pontos, start=1):
        icone = folium.DivIcon(html=(
            f"<div style='background:{cor};color:white;border-radius:50%;width:22px;height:22px;"
            f"text-align:center;font:bold 12px/22px sans-serif;border:1px solid white'>{i}</div>"))
        folium.Marker([p["lat"], p["lon"]], icon=icone, tooltip=f"{i}. {p['titulo']}",
                      popup=popup_links(f"{i}. {p['titulo']}", p["lat"], p["lon"], p.get("linhas", ()))
                      ).add_to(grupo)
    grupo.add_to(m)


def _espalhar_coincidentes(pontos, raio_graus=0.00006):
    """Vendas do mesmo prédio têm a mesma coordenada: para que todos os números
    apareçam, os marcadores coincidentes são dispostos num pequeno círculo
    (≈ 6 m). Só a exibição muda; os cálculos usam a coordenada original."""
    import math
    contagem, saida = {}, []
    for p in pontos:
        chave = (round(p["lat"], 6), round(p["lon"], 6))
        contagem.setdefault(chave, []).append(p)
    for grupo in contagem.values():
        n = len(grupo)
        for j, p in enumerate(grupo):
            q = dict(p)
            if n > 1:
                q["lat"] = p["lat"] + raio_graus * math.cos(2 * math.pi * j / n)
                q["lon"] = p["lon"] + raio_graus * math.sin(2 * math.pi * j / n)
            saida.append(q)
    return saida


def adicionar_raio(m, lat, lon, raio_m):
    folium.Circle([lat, lon], radius=raio_m, color="#d62728", fill=False, weight=2,
                  tooltip=f"Raio de {raio_m:,.0f} m".replace(",", ".")).add_to(m)


def adicionar_wms(m, mostrar=()):
    """Camadas do GeoSampa por WMS (desligadas, salvo as de `mostrar`)."""
    for rotulo, camada in geosampa.CAMADAS_WMS.items():
        folium.WmsTileLayer(url=geosampa.URL_WMS, layers=camada, fmt="image/png", transparent=True,
                            version="1.1.1", name=f"GeoSampa — {rotulo}", overlay=True,
                            control=True, show=rotulo in mostrar, opacity=0.6,
                            attr="GeoSampa / PMSP").add_to(m)


def escala_cores(valores, divergente=False, legenda=""):
    """Paleta sequencial (valores) ou divergente (resíduos), cortando 2% nas pontas."""
    v = np.asarray(valores, dtype=float)
    v = v[np.isfinite(v)]
    if divergente:
        lim = float(np.nanquantile(np.abs(v), 0.98)) if len(v) else 0.3
        escala = cm.LinearColormap(["#2166ac", "#f7f7f7", "#b2182b"], vmin=-lim, vmax=lim)
    else:
        lo, hi = np.nanquantile(v, [0.02, 0.98]) if len(v) else (0, 1)
        escala = cm.LinearColormap(["#440154", "#3b528b", "#21918c", "#5ec962", "#fde725"],
                                   vmin=float(lo), vmax=float(hi))
    escala.caption = legenda
    return escala


def adicionar_coropletico(m, gdf, coluna, escala, campos_tooltip, nome):
    """Polígonos coloridos por `coluna`; sem valor = transparente."""
    def estilo(feicao):
        valor = feicao["properties"].get(coluna)
        cor = escala(valor) if valor is not None and np.isfinite(valor) else "#00000000"
        return {"fillColor": cor, "color": "#555555", "weight": 0.2, "fillOpacity": 0.72}
    folium.GeoJson(gdf, name=nome, style_function=estilo,
                   tooltip=folium.GeoJsonTooltip(fields=list(campos_tooltip),
                                                 aliases=list(campos_tooltip.values()))).add_to(m)
    escala.add_to(m)


def finalizar(m):
    folium.LayerControl(collapsed=True).add_to(m)
    return m
