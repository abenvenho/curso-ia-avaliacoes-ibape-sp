"""
Exportação: KML (Google Earth Pro e Web), GeoJSON (QGIS) e links do Google
Maps / Street View (sem chave de API).

Observação: não é possível controlar o Google Earth "ao vivo" a partir do
app; exporta-se um arquivo KML que o usuário abre no Google Earth.
"""
import json

import simplekml


def link_google_maps(lat, lon):
    return f"https://www.google.com/maps/search/?api=1&query={lat:.6f},{lon:.6f}"


def link_street_view(lat, lon):
    return f"https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat:.6f},{lon:.6f}"


def kml_pontos(avaliando, pontos=None, nome_documento="AVM didático"):
    """avaliando: dict com nome, lat, lon, descricao.
    pontos: lista de dicts com nome, lat, lon, descricao (comparáveis/vizinhos)."""
    kml = simplekml.Kml(name=nome_documento)
    p = kml.newpoint(name=avaliando["nome"], coords=[(avaliando["lon"], avaliando["lat"])],
                     description=avaliando.get("descricao", ""))
    p.style.iconstyle.color = simplekml.Color.red
    p.style.iconstyle.scale = 1.3
    pasta = kml.newfolder(name="Comparáveis / vizinhos")
    for ponto in pontos or []:
        q = pasta.newpoint(name=ponto["nome"], coords=[(ponto["lon"], ponto["lat"])],
                           description=ponto.get("descricao", ""))
        q.style.iconstyle.color = simplekml.Color.blue
    return kml.kml()


def geojson_pontos(avaliando, pontos=None):
    def feicao(item, papel):
        props = {k: v for k, v in item.items() if k not in ("lat", "lon")}
        props["papel"] = papel
        return {"type": "Feature", "properties": props,
                "geometry": {"type": "Point", "coordinates": [item["lon"], item["lat"]]}}
    feicoes = [feicao(avaliando, "avaliando")] + [feicao(p, "comparavel") for p in pontos or []]
    return json.dumps({"type": "FeatureCollection", "features": feicoes}, ensure_ascii=False, default=str)
