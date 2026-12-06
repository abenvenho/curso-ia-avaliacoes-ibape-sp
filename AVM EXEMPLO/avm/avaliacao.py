"""
Avaliação de UM imóvel com os modelos já treinados (o app não treina nada).

    imovel = montar_imovel("apartment", local, caracteristicas, mes)
    resultado = avaliar(imovel, conjunto, extras)

`local` vem de avm.localizacao.Localizador.localizar(); `caracteristicas` é
um dicionário com os campos de CAMPOS[tipologia].
"""
import joblib
import numpy as np
import pandas as pd

from avm import config, explicabilidade
from avm.dados import criar_variaveis, faixa_de_padrao

# Campos que o usuário informa, por tipologia: (chave, rótulo, valor padrão)
CAMPOS = {
    "apartment": [("built_area_m2", "Área construída IPTU (m²) — inclui área comum", 100.0),
                  ("iptu_standard_code", "Padrão IPTU", "22"),
                  ("age_years", "Idade (anos)", 15.0),
                  ("andar", "Andar", 5.0),
                  ("lot_area_m2", "Área do terreno do condomínio (m²)", 2500.0),
                  ("undivided_share", "Fração ideal", 0.01)],
    "house": [("iptu_use_code", "Uso IPTU", "10"),
              ("built_area_m2", "Área construída IPTU (m²)", 120.0),
              ("lot_area_m2", "Área do terreno (m²)", 250.0),
              ("frontage_m", "Testada (m)", 10.0),
              ("iptu_standard_code", "Padrão IPTU", "12"),
              ("age_years", "Idade (anos)", 20.0),
              ("undivided_share", "Fração ideal (1 = lote próprio)", 1.0)],
    "commercial": [("iptu_use_code", "Uso IPTU", "30"),
                   ("built_area_m2", "Área construída IPTU (m²)", 100.0),
                   ("lot_area_m2", "Área do terreno (m²)", 1500.0),
                   ("undivided_share", "Fração ideal", 0.05),
                   ("iptu_standard_code", "Padrão IPTU", "43"),
                   ("age_years", "Idade (anos)", 20.0)],
}

USOS = {"10": "Residência", "14": "Residência e outro uso", "20": "Apartamento em condomínio",
        "30": "Escritório/consultório em condomínio", "40": "Loja", "41": "Loja em edifício em condomínio",
        "42": "Loja e residência (predomínio comercial)"}
USO_PADRAO_TIPOLOGIA = {"apartment": "20", "house": "10"}

# NBR 14653-2:2011 — grau de precisão pela amplitude do IC 80% (conferir texto vigente)
FAIXAS_PRECISAO = [(0.30, "III"), (0.40, "II"), (0.50, "I")]


def descricao_padrao(codigo):
    """'22' -> 'Residencial vertical, nível 2'."""
    tipos = {"1": "Residencial horizontal", "2": "Residencial vertical", "3": "Comercial horizontal",
             "4": "Comercial vertical"}
    codigo = str(codigo)
    return f"{tipos.get(codigo[0], 'Tipo ' + codigo[0])}, nível {codigo[1:]}"


def grau_precisao(amplitude_relativa):
    for limite, grau in FAIXAS_PRECISAO:
        if amplitude_relativa <= limite:
            return grau
    return "fora das faixas (> 50%)"


def carregar_modelos(tipologia):
    pasta = config.PASTA_MODELOS / tipologia
    conjunto = joblib.load(pasta / "conjunto_final.joblib")
    extras = joblib.load(pasta / "ensemble_e_intervalos.joblib")
    return conjunto, extras


def montar_imoveis(tipologia, locais, caracteristicas, mes_index=config.MES_DATA_BASE,
                   building_group=None):
    """Monta VÁRIOS imóveis iguais em locais diferentes (ex.: o paradigma em
    cada quadra). `locais` é um DataFrame com x_utm, y_utm, setor e
    dist_estacao_m. Usa as MESMAS variáveis do treino (criar_variaveis)."""
    c = dict(caracteristicas)
    padrao = str(c.get("iptu_standard_code"))
    n = len(locais)
    grupos = (building_group if building_group is not None else
              "novo|" + locais["x_utm"].round(0).astype(int).astype(str) + "|" +
              locais["y_utm"].round(0).astype(int).astype(str))
    linhas = pd.DataFrame({
        "property_type": tipologia, "address_unit": "", "building_group": grupos,
        "built_area_m2": float(c["built_area_m2"]), "reference_area_m2": float(c["built_area_m2"]),
        "lot_area_m2": float(c.get("lot_area_m2", c["built_area_m2"])),
        "undivided_share": float(c.get("undivided_share", 1.0)),
        "frontage_m": float(c.get("frontage_m", 0.0)), "age_years": float(c["age_years"]),
        "dist_station_m": locais["dist_estacao_m"].to_numpy(dtype=float),
        "month_index": int(mes_index), "iptu_standard_code": padrao,
        "building_class_digit": int(padrao[0]), "finish_grade": int(padrao[1:]),
        "iptu_use_code": str(c.get("iptu_use_code", USO_PADRAO_TIPOLOGIA.get(tipologia, "30"))),
        "fiscal_sector": locais["setor"].astype(str).to_numpy(),
        "x_utm": locais["x_utm"].to_numpy(dtype=float), "y_utm": locais["y_utm"].to_numpy(dtype=float),
        "declared_price_brl": np.nan}, index=range(n))
    imoveis = criar_variaveis(linhas)
    andar = c.get("andar")
    if tipologia == "apartment" and andar is not None and not pd.isna(andar):
        imoveis["andar"] = float(andar)
        imoveis["andar_ausente"] = 0
    imoveis["faixa_padrao"] = faixa_de_padrao(imoveis["finish_grade"])
    return imoveis


def montar_imovel(tipologia, local, caracteristicas, mes_index=config.MES_DATA_BASE,
                  building_group=None):
    """Monta a linha de UM imóvel (local = dicionário do Localizador)."""
    locais = pd.DataFrame([{k: local[k] for k in ("x_utm", "y_utm", "setor", "dist_estacao_m")}])
    return montar_imoveis(tipologia, locais, caracteristicas, mes_index,
                          building_group=building_group)


def avaliar(imovel, conjunto, extras, variante_intervalo="mondrian_padrao"):
    """Valor, intervalos, estimativa de cada modelo e SHAP."""
    pesos, conformais = extras["pesos"], extras["conformais"]
    area = float(imovel["reference_area_m2"].iloc[0])
    previsoes = conjunto.predict(imovel)
    y_ens = float(pesos.predict(previsoes)[0])
    vu = np.exp(y_ens)

    # Intervalos de PREDIÇÃO (conformal) do ensemble
    intervalos = []
    for nivel in config.NIVEIS_INTERVALO:
        conf = conformais[(variante_intervalo, nivel)]
        inf, sup = conf.intervalo(np.array([y_ens]), grupos=imovel["faixa_padrao"].to_numpy(),
                                  df=imovel)
        intervalos.append({"tipo": f"Predição conformal {int(round(100 * nivel))}% (ensemble)",
                           "vu_inf": np.exp(inf[0]), "vu_sup": np.exp(sup[0])})

    # Linear B: IC da estimativa central (NBR) e intervalo de predição clássico
    lin = conjunto.modelos_["linear_B"]
    iv = lin.intervalos(imovel, 0.80).iloc[0]
    amp_ic = (np.exp(iv["ic_sup"]) - np.exp(iv["ic_inf"])) / np.exp(iv["y_hat"])
    intervalos.append({"tipo": "Linear B — IC 80% da estimativa central (NBR)",
                       "vu_inf": np.exp(iv["ic_inf"]), "vu_sup": np.exp(iv["ic_sup"])})
    intervalos.append({"tipo": "Linear B — predição clássica 80% (t de Student)",
                       "vu_inf": np.exp(iv["ip_inf"]), "vu_sup": np.exp(iv["ip_sup"])})
    tab_int = pd.DataFrame(intervalos)
    tab_int["valor_inf"] = tab_int["vu_inf"] * area
    tab_int["valor_sup"] = tab_int["vu_sup"] * area

    # Estimativa de cada modelo
    nomes = ["linear_A", "linear_B", "catboost", "sar", "sar_outros_predios"]
    modelos = pd.DataFrame({"modelo": nomes,
                            "vu": [np.exp(previsoes[m].iloc[0]) for m in nomes]})
    modelos["valor"] = modelos["vu"] * area
    modelos["peso"] = modelos["modelo"].map(pesos.pesos_).fillna(0.0)

    tabela_shap, bases, _, conferencia = explicabilidade.shap_ensemble(conjunto, pesos, imovel)
    cascata = explicabilidade.cascata_em_reais(bases["ensemble"], tabela_shap["ensemble"], area)

    return {"vu": vu, "valor": vu * area, "y_ens": y_ens, "area": area,
            "intervalos": tab_int, "modelos": modelos, "grau_precisao": grau_precisao(amp_ic),
            "amplitude_ic80": amp_ic, "shap": tabela_shap, "bases": bases,
            "cascata": cascata, "conferencia_shap": conferencia}


def vizinhos_do_sar(conjunto, extras, imovel, base_treino):
    """As k vendas de 2025 que formam o Wy do SAR escolhido para o imóvel."""
    from avm import espacial
    sar = conjunto.modelos_[extras["sar_escolhido"]]
    xy = imovel[["x_utm", "y_utm"]].to_numpy(dtype=float)
    grupos_t = sar.predio_treino_ if sar.excluir_mesmo_predio else None
    grupos_q = imovel["building_group"].to_numpy() if sar.excluir_mesmo_predio else None
    idx = espacial.vizinhos(sar.xy_treino_, xy, sar.k, grupos_t, grupos_q)[0]
    vizinhos = base_treino.iloc[idx].copy()
    vizinhos["dist_m"] = np.hypot(vizinhos["x_utm"] - xy[0, 0], vizinhos["y_utm"] - xy[0, 1])
    return vizinhos.sort_values("dist_m")
