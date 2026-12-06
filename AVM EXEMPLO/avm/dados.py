"""
Leitura, saneamento e criação de variáveis.

Fluxo (usado pelo scripts/01_preparar_dados.py):
    bruto = ler_csv(...)                       -> DataFrame como veio do arquivo
    limpo, contagens, limites = sanear(bruto)  -> remove guias inválidas, conta cada regra
    limpo = criar_variaveis(limpo)             -> ln da área, idade², andar, etc.

O índice temporal (tendência de preços) também está aqui, no fim do arquivo.
"""
import re

import numpy as np
import pandas as pd
from avm import config

# Colunas que precisam ser lidas como TEXTO (zeros à esquerda importam)
COLUNAS_TEXTO = {
    "cadastral_key_sql": str, "postal_code": str, "fiscal_sector": str,
    "sector_block_key": str, "building_group": str,
    "iptu_standard_code": str, "iptu_use_code": str,
}


# ===========================================================================
# 1. Leitura
# ===========================================================================
def ler_csv(caminho):
    """Lê um CSV de ITBI mantendo as chaves como texto."""
    df = pd.read_csv(caminho, dtype=COLUNAS_TEXTO)
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])
    return df


# ===========================================================================
# 2. Saneamento
# ===========================================================================
def _marcar_vendas_em_lote(df):
    """Venda em lote = mesmo edifício + mesma data + mesmo preço, com 2 ou
    mais SQL diferentes. Devolve uma série booleana (True = faz parte de lote)."""
    chave = ["building_group", "transaction_date", "declared_price_brl"]
    n_sql = df.groupby(chave)["cadastral_key_sql"].transform("nunique")
    return n_sql >= 2


def calcular_limites_extremos(df):
    """Limites de ln(R$/m²) por tipologia: mediana ± K × desvio robusto.
    Desvio robusto = 1,4826 × MAD (equivale ao desvio-padrão numa normal)."""
    limites = {}
    for tip, grupo in df.groupby("property_type"):
        y = grupo["ln_unit_price"]
        mediana = y.median()
        desvio_robusto = 1.4826 * (y - mediana).abs().median()
        k = config.K_MAD_EXTREMOS
        limites[tip] = (mediana - k * desvio_robusto, mediana + k * desvio_robusto)
    return limites


def sanear(df, data_maxima, limites=None):
    """Aplica as regras de saneamento NA ORDEM abaixo e conta quantas guias
    cada regra remove, por tipologia.

    `limites` (dos extremos de R$/m²): se None, são calculados nestes dados
    (use no treino); no teste, passe os limites calculados no treino.

    Devolve (df_limpo, tabela_de_contagens, limites).
    """
    registro = []
    atual = df.copy()

    def aplicar(nome, remover):
        nonlocal atual
        contagem = atual.loc[remover, "property_type"].value_counts()
        linha = {"regra": nome}
        for tip in config.TIPOLOGIAS:
            linha[tip] = int(contagem.get(tip, 0))
        linha["total"] = int(remover.sum())
        registro.append(linha)
        atual = atual.loc[~remover].copy()

    registro.append({"regra": "Guias no arquivo",
                     **{t: int((atual.property_type == t).sum()) for t in config.TIPOLOGIAS},
                     "total": len(atual)})

    # (1) Janela de datas da transação
    fora = (atual.transaction_date < config.DATA_TRANSACAO_MINIMA) | \
           (atual.transaction_date > data_maxima)
    aplicar(f"Transação fora de {config.DATA_TRANSACAO_MINIMA} a {data_maxima}", fora)

    # (2) Tipologia, preço e área válidos
    invalido = ~atual.property_type.isin(config.TIPOLOGIAS) | \
               (atual.declared_price_brl <= 0) | (atual.reference_area_m2 <= 0) | \
               atual[["x_utm", "y_utm", "ln_unit_price"]].isna().any(axis=1)
    aplicar("Preço, área ou coordenada inválidos", invalido)

    # (3) Duplicatas exatas (mesmo SQL, data e preço)
    dup = atual.duplicated(["cadastral_key_sql", "transaction_date", "declared_price_brl"])
    aplicar("Duplicata exata (SQL, data, preço)", dup)

    # (4) Vendas em lote
    if config.REMOVER_VENDAS_EM_LOTE:
        aplicar("Venda em lote (mesmo edifício, data e preço)", _marcar_vendas_em_lote(atual))

    # (5) Área abaixo do mínimo plausível
    minimo = atual.property_type.map(config.AREA_MINIMA_M2)
    aplicar("Área abaixo do mínimo da tipologia", atual.reference_area_m2 < minimo)

    # (6) Extremos de R$/m² (limites do treino)
    if limites is None:
        limites = calcular_limites_extremos(atual)
    inf = atual.property_type.map({t: l[0] for t, l in limites.items()})
    sup = atual.property_type.map({t: l[1] for t, l in limites.items()})
    extremo = (atual.ln_unit_price < inf) | (atual.ln_unit_price > sup)
    aplicar(f"R$/m² extremo (mediana ± {config.K_MAD_EXTREMOS} desvios robustos)", extremo)

    registro.append({"regra": "Guias após saneamento",
                     **{t: int((atual.property_type == t).sum()) for t in config.TIPOLOGIAS},
                     "total": len(atual)})
    return atual.reset_index(drop=True), pd.DataFrame(registro), limites


# ===========================================================================
# 3. Extração do andar (apartamentos)
# ===========================================================================
# Andar escrito por extenso. Duas formas:
#   depois da palavra: "ANDAR 02", "AND 4"            -> _RE_ANDAR_DEPOIS
#   antes da palavra:  "9 AND", "9º ANDAR", "10AND."  -> _RE_ANDAR_ANTES
# (o "(?<![A-Z])" evita ler "BL8 AND" como 8º andar)
_RE_ANDAR_DEPOIS = re.compile(r"AND(?:AR)?\.?\s*(\d{1,2})\b")
_RE_ANDAR_ANTES = re.compile(r"(?<![A-Z])(\d{1,2})\s*(?:º|°|ª|O)?\s*AND(?:AR|\.|\b)")
# número da unidade depois de AP / APTO / UNID / STUDIO...
_RE_UNIDADE = re.compile(
    r"(?:\bAP(?:TO|T|ARTAMENTO)?|\bUNID(?:ADE)?|\bSTUDIO|\bFLAT|\bCOB(?:ERTURA)?|\bDUPLEX)"
    r"\s*\.?\s*(?:N[º°O.]?\s*)?(\d{1,4})"
)
_RE_NUMERO_INICIAL = re.compile(r"^\s*(\d{1,4})\b")
ANDAR_MAXIMO = 45   # acima disso o número não é andar plausível em SP


def _numero_da_unidade(texto):
    """Devolve o número da unidade como TEXTO (preserva zeros: '02'), ou None."""
    m = _RE_UNIDADE.search(texto) or _RE_NUMERO_INICIAL.search(texto)
    return m.group(1) if m else None


def _andar_explicito(texto):
    """Andar escrito por extenso no complemento, ou None."""
    m = _RE_ANDAR_DEPOIS.search(texto) or _RE_ANDAR_ANTES.search(texto)
    return int(m.group(1)) if m else None


def extrair_andar(df):
    """Extrai o andar do complemento (`address_unit`) dos apartamentos.

    Regras, em ordem de prioridade:
      1. Andar escrito por extenso ("9 AND", "9º ANDAR", "ANDAR 02").
      2. "TÉRREO" -> 0.
      3. Pelo número da unidade:
         - 4 dígitos (1605): andar = 2 primeiros dígitos (16);
         - 2 dígitos (43): andar = 1º dígito (4); "02" -> térreo (0);
         - 3 dígitos é ambíguo: 115 pode ser 11º andar/final 5 (esquema
           "dezena") ou 1º andar/final 15 (esquema "centena").
           a) se o prédio (building_group) tem alguma unidade de 2 dígitos
              (ex. 43), o prédio usa o esquema dezena: 115 -> 11;
           b) senão: dígito do meio 0 (803) -> centena (8); caso contrário
              dezena (115 -> 11), salvo se der > 30 (413 -> 4).
         Esta combinação foi a que mais acertou (91%) nos 111 casos de
         3 dígitos em que o andar também está escrito por extenso
         (a regra só dos "2 primeiros dígitos" acertou 77%).
      4. Um dígito só ("APTO 2") ou sem número -> desconhecido (NaN).

    Devolve um DataFrame com as colunas `andar` e `andar_metodo`.
    """
    texto = df["address_unit"].fillna("").str.upper()
    numero = texto.map(_numero_da_unidade)

    # Prédios que têm alguma unidade de 2 dígitos (10 a 99) -> esquema dezena
    dois_digitos = numero.str.len().eq(2) & numero.str[0].ne("0")
    predio_dezena = dois_digitos.groupby(df["building_group"]).transform("any")

    andar = pd.Series(np.nan, index=df.index)
    metodo = pd.Series("nao_extraido", index=df.index)

    for i in df.index:
        t = texto.at[i]
        explicito = _andar_explicito(t)
        if explicito is not None:
            andar.at[i], metodo.at[i] = explicito, "explicito"
            continue
        if "TERREO" in t or "TÉRREO" in t:
            andar.at[i], metodo.at[i] = 0, "terreo"
            continue
        n = numero.at[i]
        if pd.isna(n) or len(n) == 1:
            continue
        if len(n) == 4:
            andar.at[i], metodo.at[i] = int(n[:2]), "numero_4dig"
        elif len(n) == 2:
            andar.at[i], metodo.at[i] = int(n[0]), "numero_2dig"
        elif predio_dezena.at[i]:
            andar.at[i], metodo.at[i] = int(n[:2]), "numero_3dig_predio"
        elif n[1] == "0" or int(n[:2]) > 30:
            andar.at[i], metodo.at[i] = int(n[0]), "numero_3dig_regra"
        else:
            andar.at[i], metodo.at[i] = int(n[:2]), "numero_3dig_regra"

    implausivel = andar > ANDAR_MAXIMO
    andar[implausivel] = np.nan
    metodo[implausivel] = "implausivel"
    return pd.DataFrame({"andar": andar, "andar_metodo": metodo})


def andar_pelo_numero(df):
    """Andar estimado SÓ pelo número da unidade (ignora o andar explícito).
    Serve para conferir a regra numérica contra os casos em que o andar está
    escrito no complemento."""
    sem_explicito = df.copy()
    sem_explicito["address_unit"] = (
        sem_explicito["address_unit"].fillna("").str.upper()
        .str.replace(_RE_ANDAR_DEPOIS, " ", regex=True)
        .str.replace(_RE_ANDAR_ANTES, " ", regex=True)
    )
    return extrair_andar(sem_explicito)["andar"]


# ===========================================================================
# 4. Criação de variáveis
# ===========================================================================
def faixa_de_padrao(finish_grade):
    """Agrupa o nível de acabamento do IPTU em 4 faixas (para o conformal
    Mondrian e para relatórios)."""
    return pd.cut(finish_grade, bins=[-1, 1, 2, 3, 9],
                  labels=["baixo (0-1)", "medio (2)", "alto (3)", "superior (4-5)"]).astype(str)


def criar_variaveis(df):
    """Cria as variáveis explicativas usadas pelos modelos.

    Todas as escalas são escolhidas para facilitar a interpretação:
    ln de áreas e distâncias (efeito em %), idade em anos e idade²/100.
    """
    d = df.copy()
    d["y"] = np.log(d["declared_price_brl"] / d["reference_area_m2"])   # alvo: ln(R$/m²)
    d["ln_area"] = np.log(d["built_area_m2"])
    # Terreno atribuível = área do lote × fração ideal (em condomínio o lote é
    # do prédio todo; a fração ideal dá a parte da unidade)
    d["ln_terreno"] = np.log(d["lot_area_m2"] * d["undivided_share"])
    d["ln_testada"] = np.log1p(d["frontage_m"])
    d["em_condominio"] = (d["undivided_share"] < 1).astype(int)
    d["idade"] = d["age_years"].astype(float)
    d["idade2"] = d["idade"] ** 2 / 100
    d["ln_dist_estacao"] = np.log(d["dist_station_m"])
    d["t"] = d["month_index"].astype(float)               # meses desde jan/2025
    d["padrao"] = d["iptu_standard_code"].astype(str)
    d["faixa_padrao"] = faixa_de_padrao(d["finish_grade"])
    d["uso"] = d["iptu_use_code"].astype(str)
    d["setor"] = d["fiscal_sector"].astype(str)
    # Coordenadas rotacionadas 45° (ajudam as árvores a "cortar" na diagonal)
    d["x_rot45"] = (d["x_utm"] + d["y_utm"]) / np.sqrt(2)
    d["y_rot45"] = (d["x_utm"] - d["y_utm"]) / np.sqrt(2)
    # Célula da grade de 1 km (unidade da validação espacial)
    c = config.TAMANHO_CELULA_M
    d["celula"] = ((d["x_utm"] // c).astype(int).astype(str) + "_" +
                   (d["y_utm"] // c).astype(int).astype(str))

    # Andar (só faz sentido para apartamentos)
    d["andar"] = np.nan
    d["andar_metodo"] = "nao_se_aplica"
    apto = d["property_type"] == "apartment"
    if apto.any():
        extraido = extrair_andar(d.loc[apto])
        d.loc[apto, "andar"] = extraido["andar"]
        d.loc[apto, "andar_metodo"] = extraido["andar_metodo"]
    d["andar_ausente"] = d["andar"].isna().astype(int)
    return d


# ===========================================================================
# 5. Índice temporal (modelo hedônico com dummies de mês)
# ===========================================================================
_FORMULA_HEDONICA = {
    "apartment": "y ~ ln_area + idade + idade2 + ln_terreno + ln_dist_estacao + C(padrao) + C(setor)",
    "house": "y ~ ln_area + ln_terreno + ln_testada + em_condominio + idade + idade2"
             " + ln_dist_estacao + C(padrao) + C(setor)",
    "commercial": "y ~ ln_area + ln_terreno + idade + idade2 + ln_dist_estacao"
                  " + C(uso) + C(padrao) + C(setor)",
}


def indice_temporal_mensal(df, tipologia):
    """Estima o índice de preços mês a mês, controlando as características
    e a localização (setor fiscal): é o "preço do mesmo imóvel" em cada mês.

    Devolve um DataFrame com o mês, o coeficiente (ln), o índice (data-base =
    dez/2025 = 100) e o número de vendas do mês. Inclui também a tendência
    linear (taxa mensal) estimada no mesmo modelo, para comparação."""
    import statsmodels.formula.api as smf   # importado só aqui (o app não precisa)

    d = df[df.property_type == tipologia].copy()
    d["mes"] = d["month_index"].astype(int)
    base = _FORMULA_HEDONICA[tipologia]
    mes_ref = config.MES_DATA_BASE
    modelo_dummies = smf.ols(base + f" + C(mes, Treatment({mes_ref}))", data=d).fit()
    modelo_tendencia = smf.ols(base + " + t", data=d).fit()

    meses = sorted(d["mes"].unique())
    linhas = []
    for m in meses:
        nome = f"C(mes, Treatment({mes_ref}))[T.{m}]"
        coef = 0.0 if m == mes_ref else modelo_dummies.params[nome]
        ep = 0.0 if m == mes_ref else modelo_dummies.bse[nome]
        linhas.append({"month_index": m, "n_vendas": int((d["mes"] == m).sum()),
                       "coef_ln": coef, "erro_padrao": ep,
                       "indice": 100 * np.exp(coef)})
    tabela = pd.DataFrame(linhas)
    g = modelo_tendencia.params["t"]
    tabela["indice_tendencia"] = 100 * np.exp(g * (tabela["month_index"] - mes_ref))
    tabela["mes"] = [rotulo_mes(m) for m in tabela["month_index"]]
    resumo = {"taxa_mensal": g, "erro_padrao_taxa": modelo_tendencia.bse["t"],
              "taxa_anual_pct": 100 * (np.exp(12 * g) - 1)}
    return tabela, resumo


def rotulo_mes(month_index):
    """0 -> 'jan/2025', 11 -> 'dez/2025', -1 -> 'dez/2024'."""
    nomes = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
    ano = 2025 + int(month_index) // 12
    return f"{nomes[int(month_index) % 12]}/{ano}"


class CorrecaoTemporal:
    """Leva ln(R$/m²) para a data-base e de volta, com tendência log-linear:

        y_data_base = y − g · (t − t_base)
        y_na_data_t = y_data_base + g · (t − t_base)

    `g` é a taxa mensal estimada pelo modelo linear (coeficiente de t).
    Árvores (CatBoost) não extrapolam t além do treino; com esta correção elas
    aprendem só a estrutura de preços na data-base e a tendência é reaplicada
    por fora — o que permite projetar 2026."""

    def __init__(self, taxa_mensal, mes_base=config.MES_DATA_BASE):
        self.taxa_mensal = float(taxa_mensal)
        self.mes_base = mes_base

    def para_data_base(self, y, t):
        return np.asarray(y) - self.taxa_mensal * (np.asarray(t) - self.mes_base)

    def da_data_base(self, y_base, t):
        return np.asarray(y_base) + self.taxa_mensal * (np.asarray(t) - self.mes_base)
