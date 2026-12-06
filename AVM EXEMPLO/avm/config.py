"""
Configuração central do AVM didático.

Tudo o que é "parâmetro" do projeto fica aqui: caminhos, semente, regras de
saneamento, esquema de validação, hiperparâmetros e imóveis paradigma.
Mudou uma regra? Mude aqui e rode os scripts de novo.

Cada decisão abaixo é uma HIPÓTESE de trabalho. As que foram decididas com o
usuário estão marcadas com [DECISÃO DO USUÁRIO, data].
"""
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Caminhos
# ---------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parents[1]
PASTA_DADOS = RAIZ / "DADOS"                   # somente leitura
PASTA_CACHE = RAIZ / "cache"                   # intermediários (parquet)
PASTA_MODELOS = RAIZ / "modelos_treinados"     # modelos ajustados
PASTA_RELATORIOS = RAIZ / "relatorios"         # relatórios .md, .csv e figuras

# Modo NUVEM (app publicado): não há DADOS/ nem cache/ (ficam fora do git); o
# app usa o pacote enxuto `implantacao/`, gerado pelo script 06, sem SQL e sem
# número da unidade. Em qualquer computador com a pasta DADOS/ nada muda.
PASTA_IMPLANTACAO = RAIZ / "implantacao"
MODO_NUVEM = not PASTA_DADOS.exists() and (PASTA_IMPLANTACAO / "cache").exists()
if MODO_NUVEM:
    PASTA_DADOS = PASTA_IMPLANTACAO / "dados"
    PASTA_CACHE = PASTA_IMPLANTACAO / "cache"
    PASTA_MODELOS = PASTA_IMPLANTACAO / "modelos_treinados"

ARQUIVO_TREINO = PASTA_DADOS / "itbi_sp_2025_train_en.csv"
ARQUIVO_TESTE = PASTA_DADOS / "itbi_sp_2026_test_en.csv"

# ---------------------------------------------------------------------------
# Reprodutibilidade
# ---------------------------------------------------------------------------
SEED = 42

# ---------------------------------------------------------------------------
# Tipologias (um modelo separado para cada uma)
# ---------------------------------------------------------------------------
TIPOLOGIAS = ["apartment", "house", "commercial"]
NOME_TIPOLOGIA = {"apartment": "Apartamento", "house": "Casa", "commercial": "Comercial"}

# ---------------------------------------------------------------------------
# Saneamento
# ---------------------------------------------------------------------------
# [DECISÃO DO USUÁRIO, 19/11/2026] Corte inferior da data de transação.
# Com 01/12/2024 todo mês do índice temporal tem >= 660 vendas; jul-nov/2024
# tinham só 4 a 31 vendas por mês.
DATA_TRANSACAO_MINIMA = "2024-12-01"
# Guias pagas em 2025 com transação depois de dez/2025 pertencem ao período de
# teste e saem do treino (são 12).
DATA_TRANSACAO_MAXIMA_TREINO = "2025-12-31"

# [DECISÃO DO USUÁRIO, 19/11/2026] "Vendas em lote" = mesmo edifício, mesma
# data e mesmo preço, com 2 ou mais imóveis (SQL) diferentes. O preço costuma
# ser rateado, não negociado unidade a unidade. Regra: remover o lote inteiro.
REMOVER_VENDAS_EM_LOTE = True

# Área mínima plausível (m²) por tipologia. Abaixo disso a guia costuma ser
# vaga de garagem, box ou erro de cadastro.
AREA_MINIMA_M2 = {"apartment": 20, "house": 25, "commercial": 15}

# Extremos de R$/m²: remove guias cujo ln(R$/m²) se afasta da mediana da
# tipologia mais que K desvios robustos (1,4826 × MAD). Os limites são
# calculados NO TREINO e aplicados igualmente ao teste (sem espiar o teste).
K_MAD_EXTREMOS = 3.5

# ---------------------------------------------------------------------------
# Índice temporal (correção da tendência de preços)
# ---------------------------------------------------------------------------
# Data-base dos modelos: dez/2025 (último mês do treino). month_index = meses
# desde jan/2025, então dez/2025 = 11.
MES_DATA_BASE = 11

# ---------------------------------------------------------------------------
# Validação
# ---------------------------------------------------------------------------
N_FOLDS = 5
# [DECISÃO DO USUÁRIO, 19/11/2026] Esquema espacial principal: células de uma
# grade de 1 km sorteadas em 5 folds. Nunca divide um edifício. É o esquema
# usado para os pesos do ensemble, para o conformal e para o early stopping.
TAMANHO_CELULA_M = 1000
# Os 10 spatial_block do hackathon (k-means de 10 regiões) entram só como
# "teste de estresse": avaliar uma região inteira sem nenhum dado dela.

# Folds rodam em paralelo, em processos separados (acelera a validação)
N_PROCESSOS = max(1, min(5, (os.cpu_count() or 2) // 2))

# Níveis dos intervalos (80% dialoga com a NBR 14653-2; 95% para comparação)
NIVEIS_INTERVALO = [0.80, 0.95]

# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------
# Categorias (padrão, uso) com menos observações que isto viram "outros"
MIN_OBS_CATEGORIA = 30
# Setores fiscais com menos vendas que isto viram "outros" no linear B
MIN_OBS_SETOR = 10

# Variáveis explicativas por tipologia (as mesmas em todos os modelos; o que
# muda é como cada modelo trata a LOCALIZAÇÃO — ver CLAUDE.md §6.1)
VARIAVEIS_NUMERICAS = {
    "apartment": ["ln_area", "idade", "idade2", "andar", "andar_ausente",
                  "ln_terreno", "ln_dist_estacao"],
    "house": ["ln_area", "ln_terreno", "ln_testada", "em_condominio",
              "idade", "idade2", "ln_dist_estacao"],
    "commercial": ["ln_area", "ln_terreno", "idade", "idade2", "ln_dist_estacao"],
}
VARIAVEIS_CATEGORICAS = {
    "apartment": ["padrao"],
    "house": ["padrao", "uso"],
    "commercial": ["padrao", "uso"],
}

PARAMETROS_CATBOOST = dict(
    loss_function="RMSE",
    depth=7,
    learning_rate=0.05,
    iterations=3000,            # teto; o early stopping escolhe o número real
    l2_leaf_reg=3,
    od_type="Iter",
    od_wait=150,                # para após 150 iterações sem melhora
    random_seed=SEED,
    thread_count=-1,
    verbose=False,
    allow_writing_files=False,
)

# SAR: pesos espaciais KNN
K_VIZINHOS_SAR = 10
JITTER_MAXIMO_M = 1.0   # desempate de coordenadas idênticas (mesmo edifício)
TAMANHO_AMOSTRA_ML_LAG = 10_000   # subamostra para comparar ML x 2SLS
# Duas hipóteses para a matriz W, testadas na validação espacial:
#   "knn"            -> os 10 vizinhos mais próximos (pode ser o mesmo prédio)
#   "knn_outros_predios" -> os 10 vizinhos mais próximos de OUTROS prédios
# O ensemble usa a que tiver menor MdAPE na validação por grade de 1 km.
VARIANTES_W_SAR = ["knn", "knn_outros_predios"]

# ---------------------------------------------------------------------------
# Imóveis paradigma ("planta genérica de valores" do modelo — Fase 3)
# ---------------------------------------------------------------------------
# Valores próximos das medianas de cada tipologia no treino. A área é a do IPTU
# (para apartamentos inclui a área comum: 100 m² IPTU ≈ 65–70 m² privativos).
PARADIGMAS = {
    "apartment": dict(built_area_m2=100, iptu_standard_code="22", age_years=15, andar=5,
                      lot_area_m2=2500, undivided_share=0.0092),          # terreno atribuível 23 m²
    "house": dict(iptu_use_code="10", built_area_m2=120, lot_area_m2=160, frontage_m=7,
                  iptu_standard_code="12", age_years=30, undivided_share=1.0),
    "commercial": dict(iptu_use_code="30", built_area_m2=80, lot_area_m2=1800, undivided_share=0.0067,
                       iptu_standard_code="43", age_years=15),            # escritório, terreno 12 m²
}
DESCRICAO_PARADIGMA = {
    "apartment": "apartamento de 100 m² de área IPTU (≈ 65–70 m² privativos), padrão 22, 15 anos, 5º andar",
    "house": "casa de 120 m² em lote próprio de 160 m² (testada 7 m), padrão 12, 30 anos",
    "commercial": "escritório de 80 m² de área IPTU, padrão 43, 15 anos",
}
# A planta genérica só é desenhada onde há vendas da tipologia a até esta distância
DIST_MAX_EXTRAPOLACAO_M = 1000
RESOLUCAO_H3 = 8          # hexágonos de ≈ 0,74 km²
MIN_VENDAS_HEXAGONO = 10
