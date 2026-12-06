# Validação do AVM — Fase 1

Gerado por `scripts/03_validar.py`. Semente = 42. Números de toda a tabela também em
`relatorios/validacao.csv`.

**Como ler.** Razão R = valor previsto / preço declarado. **MdAPE** = erro percentual mediano
(metade das vendas erra menos que isso). **Nível** = mediana de R (IAAO: 0,90 a 1,10; abaixo de 1 o
modelo subavalia). **COD** = dispersão das razões em torno da mediana (IAAO, residencial: até 15 em
áreas heterogêneas). **PRD** = viés por faixa de preço (IAAO: 0,98 a 1,03; acima disso os imóveis
caros saem subavaliados em relação aos baratos). **R² (ln)** = variância de ln(R$/m²) explicada.

Esquemas de validação:
- **Aleatória**: sorteia vendas. O vizinho de andar fica no treino e o imóvel no teste: vaza.
- **Por prédio**: nenhum prédio aparece no treino e no teste ao mesmo tempo.
- **Grade de 1 km** (principal): células de 1 km sorteadas em 5 folds. Simula avaliar um prédio novo
  num bairro conhecido. É dela que saem os pesos do ensemble e os intervalos conformais.
- **10 regiões** (estresse): deixa de fora uma região inteira da cidade (k-means do hackathon).
  O setor fiscal da venda retida quase nunca existe no treino; o linear B usa então o efeito médio.
- **Temporal**: modelos treinados com as vendas de 2025, avaliados nas vendas de 2026 (até ago/2026).

## 1. Resumo — ensemble, MdAPE (%) por esquema

| tipologia | aleatória | por prédio | grade 1 km | 10 regiões | temporal 2026 |
|---|---|---|---|---|---|
| Apartamento | 13,3 | 14,8 | 15,5 | 19,4 | 13,7 |
| Casa | 19,5 | 20,0 | 20,2 | 22,1 | 18,8 |
| Comercial | 23,9 | 25,3 | 26,3 | 31,0 | 22,8 |

- **Apartamento**: MdAPE do ensemble 13,3% na validação aleatória, 14,8% agrupando por prédio, 15,5% na grade de 1 km, 19,4% nas 10 regiões e 13,7% no teste 2026. A validação aleatória subestima o erro em 2,2 pontos em relação à grade de 1 km.
  Pesos: Linear B (setor fiscal) 0%, CatBoost 86%, SAR (W: 10 vizinhos de outros prédios) 14%. Melhor modelo individual na grade: CatBoost; o ensemble praticamente empata com ele (ganho < 0,05 ponto).
  No teste 2026 o nível (mediana previsto/preço) foi 0,947: o modelo treinado em 2025 **subavalia** as vendas de 2026 em cerca de 5,3%. PRD = 1,087 na grade de 1 km: acima de 1,03, os imóveis caros saem subavaliados e os baratos superavaliados (regressão à média, típica de AVM).
  Variante de W do SAR: a escolhida pela grade de 1 km (SAR (W: 10 vizinhos de outros prédios)) é pior no teste 2026 (18,4% contra 16,2%). Qual W é "melhor" depende da pergunta: prédio novo (grade) ou prédio que já teve vendas (uso real).
- **Casa**: MdAPE do ensemble 19,5% na validação aleatória, 20,0% agrupando por prédio, 20,2% na grade de 1 km, 22,1% nas 10 regiões e 18,8% no teste 2026. A validação aleatória subestima o erro em 0,7 pontos em relação à grade de 1 km.
  Pesos: Linear B (setor fiscal) 11%, CatBoost 78%, SAR (W: 10 vizinhos) 11%. Melhor modelo individual na grade: CatBoost; o ensemble ganha 0,1 ponto(s) de MdAPE sobre ele.
  No teste 2026 o nível (mediana previsto/preço) foi 0,933: o modelo treinado em 2025 **subavalia** as vendas de 2026 em cerca de 6,7%. PRD = 1,139 na grade de 1 km: acima de 1,03, os imóveis caros saem subavaliados e os baratos superavaliados (regressão à média, típica de AVM).
- **Comercial**: MdAPE do ensemble 23,9% na validação aleatória, 25,3% agrupando por prédio, 26,3% na grade de 1 km, 31,0% nas 10 regiões e 22,8% no teste 2026. A validação aleatória subestima o erro em 2,4 pontos em relação à grade de 1 km.
  Pesos: Linear B (setor fiscal) 2%, CatBoost 79%, SAR (W: 10 vizinhos de outros prédios) 19%. Melhor modelo individual na grade: CatBoost; o ensemble praticamente empata com ele (ganho < 0,05 ponto).
  No teste 2026 o nível (mediana previsto/preço) foi 0,989: o modelo treinado em 2025 **subavalia** as vendas de 2026 em cerca de 1,1%. PRD = 1,212 na grade de 1 km: acima de 1,03, os imóveis caros saem subavaliados e os baratos superavaliados (regressão à média, típica de AVM).
  Variante de W do SAR: a escolhida pela grade de 1 km (SAR (W: 10 vizinhos de outros prédios)) é pior no teste 2026 (29,0% contra 25,4%). Qual W é "melhor" depende da pergunta: prédio novo (grade) ou prédio que já teve vendas (uso real).

**Por que o teste 2026 erra menos que a grade de 1 km?** Porque no uso real o entorno do imóvel está
no treino: vizinhos a poucos metros e, muitas vezes, vendas anteriores no mesmo prédio (85% dos
apartamentos de 2026; só 8% das casas, que raramente repetem o lote). A grade de 1 km retira de
propósito o entorno imediato. O teste temporal mede o uso real; a grade mede o caso difícil (imóvel
num quarteirão sem nenhuma venda conhecida).

| tipologia | % do teste em prédio com venda em 2025 | MdAPE prédio já visto (%) | MdAPE prédio novo (%) | MdAPE grade 1 km (%) |
|---|---|---|---|---|
| Apartamento | 84,8 | 13,6 | 15,0 | 15,5 |
| Casa | 7,9 | 16,4 | 19,0 | 20,2 |
| Comercial | 52,4 | 18,8 | 29,7 | 26,3 |

## 2. Pesos do ensemble (NNLS, estimados na grade de 1 km)

| tipologia | Linear B (setor fiscal) | CatBoost | SAR (W: 10 vizinhos de outros prédios) | SAR (W: 10 vizinhos) |
|---|---|---|---|---|
| Apartamento | 0 | 0,864 | 0,136 | 0 |
| Casa | 0,111 | 0,782 | 0 | 0,106 |
| Comercial | 0,0232 | 0,787 | 0,190 | 0 |

## 3. Resultados por tipologia

### Apartamento

MdAPE (%) por modelo e esquema de validação:

| modelo | aleatória | por prédio | grade 1 km | 10 regiões | temporal 2026 |
|---|---|---|---|---|---|
| Linear A (sem localização) | 22,2 | 22,3 | 22,3 | 23,0 | 22,3 |
| Linear B (setor fiscal) | 16,7 | 17,0 | 18,1 | 25,5 | 17,1 |
| CatBoost | 13,1 | 14,8 | 15,5 | 19,9 | 13,5 |
| SAR (W: 10 vizinhos) | 15,7 | 18,2 | 19,3 | 22,0 | 16,2 |
| SAR (W: 10 vizinhos de outros prédios) | 18,0 | 18,3 | 19,0 | 21,4 | 18,4 |
| Média simples dos 3 | 15,0 | 15,8 | 16,5 | 20,3 | 15,5 |
| Ensemble (NNLS) | 13,3 | 14,8 | 15,5 | 19,4 | 13,7 |

Todas as métricas — validação principal (grade de 1 km):

| modelo | nível (mediana da razão) | MdAPE (%) | MAPE (%) | ±10% (%) | ±20% (%) | COD | PRD | R² (ln) |
|---|---|---|---|---|---|---|---|---|
| Linear A (sem localização) | 0,994 | 22,3 | 29,5 | 23,6 | 45,3 | 29,7 | 1,159 | 0,327 |
| Linear B (setor fiscal) | 0,986 | 18,1 | 24,4 | 29,0 | 54,6 | 24,7 | 1,102 | 0,531 |
| CatBoost | 0,975 | 15,5 | 21,0 | 33,6 | 61,5 | 21,4 | 1,080 | 0,631 |
| SAR (W: 10 vizinhos) | 0,962 | 19,3 | 24,8 | 26,9 | 51,6 | 25,5 | 1,118 | 0,500 |
| SAR (W: 10 vizinhos de outros prédios) | 0,980 | 19,0 | 25,0 | 27,5 | 52,4 | 25,4 | 1,127 | 0,504 |
| Média simples dos 3 | 0,981 | 16,5 | 22,0 | 31,8 | 59,0 | 22,4 | 1,103 | 0,604 |
| Ensemble (NNLS) | 0,975 | 15,5 | 20,9 | 33,8 | 61,6 | 21,3 | 1,087 | 0,634 |

Todas as métricas — teste temporal 2026:

| modelo | nível (mediana da razão) | MdAPE (%) | MAPE (%) | ±10% (%) | ±20% (%) | COD | PRD | R² (ln) |
|---|---|---|---|---|---|---|---|---|
| Linear A (sem localização) | 0,964 | 22,3 | 28,3 | 23,3 | 45,5 | 29,2 | 1,163 | 0,317 |
| Linear B (setor fiscal) | 0,947 | 17,1 | 21,6 | 30,6 | 57,3 | 22,3 | 1,099 | 0,579 |
| CatBoost | 0,946 | 13,5 | 17,9 | 37,9 | 67,9 | 18,3 | 1,068 | 0,696 |
| SAR (W: 10 vizinhos) | 0,950 | 16,2 | 21,0 | 32,3 | 59,5 | 21,6 | 1,108 | 0,597 |
| SAR (W: 10 vizinhos de outros prédios) | 0,953 | 18,4 | 23,4 | 28,0 | 53,6 | 24,2 | 1,124 | 0,520 |
| Média simples dos 3 | 0,948 | 15,5 | 19,8 | 33,3 | 62,1 | 20,3 | 1,097 | 0,643 |
| Ensemble (NNLS) | 0,947 | 13,7 | 18,1 | 37,6 | 67,4 | 18,4 | 1,076 | 0,693 |

### Casa

MdAPE (%) por modelo e esquema de validação:

| modelo | aleatória | por prédio | grade 1 km | 10 regiões | temporal 2026 |
|---|---|---|---|---|---|
| Linear A (sem localização) | 25,2 | 25,2 | 25,1 | 25,7 | 23,9 |
| Linear B (setor fiscal) | 21,3 | 21,2 | 21,9 | 25,4 | 20,7 |
| CatBoost | 19,5 | 19,9 | 20,3 | 22,4 | 18,8 |
| SAR (W: 10 vizinhos) | 22,2 | 22,5 | 22,9 | 24,2 | 21,6 |
| SAR (W: 10 vizinhos de outros prédios) | 22,4 | 22,5 | 23,0 | 24,2 | 21,8 |
| Média simples dos 3 | 20,2 | 20,4 | 20,9 | 22,7 | 19,5 |
| Ensemble (NNLS) | 19,5 | 20,0 | 20,2 | 22,1 | 18,8 |

Todas as métricas — validação principal (grade de 1 km):

| modelo | nível (mediana da razão) | MdAPE (%) | MAPE (%) | ±10% (%) | ±20% (%) | COD | PRD | R² (ln) |
|---|---|---|---|---|---|---|---|---|
| Linear A (sem localização) | 0,994 | 25,1 | 34,6 | 21,3 | 41,0 | 34,8 | 1,219 | 0,224 |
| Linear B (setor fiscal) | 0,972 | 21,9 | 30,0 | 23,5 | 46,1 | 30,8 | 1,158 | 0,395 |
| CatBoost | 0,973 | 20,3 | 28,1 | 25,9 | 49,4 | 28,8 | 1,129 | 0,474 |
| SAR (W: 10 vizinhos) | 0,981 | 22,9 | 31,5 | 22,5 | 44,3 | 32,0 | 1,187 | 0,365 |
| SAR (W: 10 vizinhos de outros prédios) | 0,984 | 23,0 | 31,5 | 22,5 | 44,3 | 32,0 | 1,187 | 0,364 |
| Média simples dos 3 | 0,974 | 20,9 | 28,6 | 24,9 | 48,1 | 29,3 | 1,160 | 0,458 |
| Ensemble (NNLS) | 0,973 | 20,2 | 28,0 | 25,8 | 49,5 | 28,7 | 1,139 | 0,479 |

Todas as métricas — teste temporal 2026:

| modelo | nível (mediana da razão) | MdAPE (%) | MAPE (%) | ±10% (%) | ±20% (%) | COD | PRD | R² (ln) |
|---|---|---|---|---|---|---|---|---|
| Linear A (sem localização) | 0,956 | 23,9 | 31,8 | 22,6 | 42,7 | 33,0 | 1,195 | 0,236 |
| Linear B (setor fiscal) | 0,932 | 20,7 | 27,2 | 25,1 | 48,3 | 28,5 | 1,138 | 0,426 |
| CatBoost | 0,934 | 18,8 | 25,1 | 27,0 | 52,7 | 26,1 | 1,112 | 0,507 |
| SAR (W: 10 vizinhos) | 0,937 | 21,6 | 28,4 | 24,2 | 46,7 | 29,8 | 1,160 | 0,392 |
| SAR (W: 10 vizinhos de outros prédios) | 0,937 | 21,8 | 28,6 | 24,1 | 46,4 | 30,0 | 1,162 | 0,386 |
| Média simples dos 3 | 0,934 | 19,5 | 25,8 | 26,2 | 51,1 | 26,9 | 1,138 | 0,484 |
| Ensemble (NNLS) | 0,933 | 18,8 | 25,1 | 27,1 | 52,5 | 26,1 | 1,121 | 0,508 |

### Comercial

MdAPE (%) por modelo e esquema de validação:

| modelo | aleatória | por prédio | grade 1 km | 10 regiões | temporal 2026 |
|---|---|---|---|---|---|
| Linear A (sem localização) | 31,5 | 31,7 | 32,5 | 33,2 | 31,5 |
| Linear B (setor fiscal) | 27,7 | 29,3 | 31,5 | 36,7 | 26,6 |
| CatBoost | 23,1 | 25,1 | 26,2 | 31,7 | 21,9 |
| SAR (W: 10 vizinhos) | 25,7 | 28,9 | 30,7 | 32,4 | 25,4 |
| SAR (W: 10 vizinhos de outros prédios) | 29,1 | 29,0 | 30,2 | 31,9 | 29,0 |
| Média simples dos 3 | 25,8 | 26,2 | 27,8 | 32,3 | 24,2 |
| Ensemble (NNLS) | 23,9 | 25,3 | 26,3 | 31,0 | 22,8 |

Todas as métricas — validação principal (grade de 1 km):

| modelo | nível (mediana da razão) | MdAPE (%) | MAPE (%) | ±10% (%) | ±20% (%) | COD | PRD | R² (ln) |
|---|---|---|---|---|---|---|---|---|
| Linear A (sem localização) | 1,013 | 32,5 | 45,4 | 16,7 | 31,6 | 44,8 | 1,302 | 0,0989 |
| Linear B (setor fiscal) | 0,964 | 31,5 | 42,2 | 16,8 | 33,8 | 43,6 | 1,287 | 0,158 |
| CatBoost | 0,979 | 26,2 | 37,2 | 19,8 | 39,1 | 38,0 | 1,190 | 0,341 |
| SAR (W: 10 vizinhos) | 1,011 | 30,7 | 43,3 | 17,3 | 33,8 | 42,8 | 1,274 | 0,215 |
| SAR (W: 10 vizinhos de outros prédios) | 1,004 | 30,2 | 42,0 | 17,6 | 35,1 | 41,8 | 1,273 | 0,226 |
| Média simples dos 3 | 0,976 | 27,8 | 38,1 | 20,4 | 38,6 | 39,0 | 1,255 | 0,317 |
| Ensemble (NNLS) | 0,982 | 26,3 | 37,1 | 20,8 | 39,6 | 37,8 | 1,212 | 0,349 |

Todas as métricas — teste temporal 2026:

| modelo | nível (mediana da razão) | MdAPE (%) | MAPE (%) | ±10% (%) | ±20% (%) | COD | PRD | R² (ln) |
|---|---|---|---|---|---|---|---|---|
| Linear A (sem localização) | 0,967 | 31,5 | 43,6 | 17,4 | 32,8 | 44,9 | 1,371 | 0,159 |
| Linear B (setor fiscal) | 0,986 | 26,6 | 37,5 | 18,9 | 38,4 | 38,0 | 1,300 | 0,341 |
| CatBoost | 0,994 | 21,9 | 32,5 | 25,6 | 46,3 | 32,6 | 1,163 | 0,459 |
| SAR (W: 10 vizinhos) | 0,975 | 25,4 | 35,5 | 21,0 | 41,1 | 36,4 | 1,309 | 0,378 |
| SAR (W: 10 vizinhos de outros prédios) | 0,979 | 29,0 | 38,9 | 18,7 | 36,4 | 39,7 | 1,341 | 0,297 |
| Média simples dos 3 | 0,983 | 24,2 | 34,7 | 20,8 | 42,0 | 35,2 | 1,273 | 0,417 |
| Ensemble (NNLS) | 0,989 | 22,8 | 32,7 | 23,7 | 45,2 | 33,1 | 1,203 | 0,456 |


## 4. Efeito da correção temporal no teste 2026

Estratégia: o coeficiente de tempo do linear B (tendência log-linear) leva os preços a dez/2025;
CatBoost e SAR são treinados nessa data-base e o índice é reaplicado na previsão. "Ingênuo" = o
CatBoost recebe o mês como variável (e repete o último trecho de 2025), o linear e o SAR ignoram o tempo.

Tendência estimada no treino 2025: Apartamento 0,01%/ano, Casa -0,97%/ano, Comercial 2,16%/ano.

| tipologia | modelo | nível ingênuo | nível corrigido | MdAPE ingênuo (%) | MdAPE corrigido (%) |
|---|---|---|---|---|---|
| Apartamento | Linear B (setor fiscal) | 0,947 | 0,947 | 17,1 | 17,1 |
| Apartamento | CatBoost | 0,933 | 0,946 | 14,2 | 13,5 |
| Apartamento | SAR (W: 10 vizinhos de outros prédios) | 0,953 | 0,953 | 18,4 | 18,4 |
| Apartamento | Ensemble (NNLS) | 0,936 | 0,947 | 14,2 | 13,7 |
| Casa | Linear B (setor fiscal) | 0,940 | 0,932 | 20,6 | 20,7 |
| Casa | CatBoost | 0,924 | 0,934 | 19,1 | 18,8 |
| Casa | SAR (W: 10 vizinhos) | 0,945 | 0,937 | 21,5 | 21,6 |
| Casa | Ensemble (NNLS) | 0,926 | 0,933 | 19,0 | 18,8 |
| Comercial | Linear B (setor fiscal) | 0,969 | 0,986 | 26,3 | 26,6 |
| Comercial | CatBoost | 0,991 | 0,994 | 22,7 | 21,9 |
| Comercial | SAR (W: 10 vizinhos de outros prédios) | 0,961 | 0,979 | 29,1 | 29,0 |
| Comercial | Ensemble (NNLS) | 0,983 | 0,989 | 23,1 | 22,8 |

**Nível mês a mês no teste** (mediana de previsto/preço, ensemble corrigido):

| mes | Apartamento | Casa | Comercial |
|---|---|---|---|
| dez/2025 | 0,940 | 0,921 | — |
| jan/2026 | 0,953 | 0,964 | 0,952 |
| fev/2026 | 0,956 | 0,936 | 1,003 |
| mar/2026 | 0,950 | 0,938 | 0,990 |
| abr/2026 | 0,949 | 0,929 | 0,993 |
| mai/2026 | 0,948 | 0,924 | 1,001 |
| jun/2026 | 0,935 | 0,914 | 0,989 |
| jul/2026 | 0,939 | 0,936 | 0,968 |
| ago/2026 | 1,044 | — | — |

**Diagnóstico a posteriori** (usa o próprio teste; serve só para separar os dois tipos de erro, não é
um modelo utilizável): quanto o MdAPE cairia se soubéssemos de antemão o nível de preços de 2026.

| tipologia | deslocamento_ln | deslocamento_% | MdAPE ensemble (%) | MdAPE com nível conhecido (%) |
|---|---|---|---|---|
| Apartamento | 0,0545 | 5,604 | 13,7 | 12,9 |
| Casa | 0,0694 | 7,187 | 18,8 | 18,1 |
| Comercial | 0,0113 | 1,140 | 22,8 | 22,6 |

## 5. Intervalos — "prometeu X%, cobriu Y%"

Intervalos conformais do ensemble (calibrados nos resíduos fora do fold da grade de 1 km) e intervalos
clássicos do linear B (distribuição t). O **intervalo de confiança da média** (IC) responde "onde está
o valor médio de imóveis iguais a este" e **não** se destina a conter o preço de um imóvel; aparece aqui
só para mostrar a diferença em relação ao **intervalo de predição**.

| tipologia | intervalo | nível prometido | cobertura CV grade 1 km (%) | cobertura teste 2026 (%) | cobertura 2026 com nível conhecido (%) | amplitude mediana (% do valor) |
|---|---|---|---|---|---|---|
| Apartamento | conformal global | 80% | 80,0 | 84,4 | 85,2 | 63,5 |
| Apartamento | conformal global | 95% | 95,0 | 96,6 | 96,4 | 109,1 |
| Apartamento | conformal mondrian_padrao | 80% | 80,0 | 84,4 | 85,2 | 60,4 |
| Apartamento | conformal mondrian_padrao | 95% | 95,0 | 96,5 | 96,2 | 101,6 |
| Apartamento | conformal normalizado_local | 80% | 80,9 | 82,6 | 83,8 | 60,9 |
| Apartamento | conformal normalizado_local | 95% | 95,4 | 96,3 | 96,1 | 110,2 |
| Apartamento | linear B — predição clássico (t) | 80% | — | 81,6 | — | 72,1 |
| Apartamento | linear B — IC da média (NÃO é p/ um imóvel) | 80% | — | 6,378 | — | 3,433 |
| Apartamento | linear B — predição clássico (t) | 95% | — | 94,8 | — | 113,3 |
| Apartamento | linear B — IC da média (NÃO é p/ um imóvel) | 95% | — | 9,652 | — | 5,250 |
| Casa | conformal global | 80% | 80,0 | 82,6 | 83,5 | 85,8 |
| Casa | conformal global | 95% | 95,0 | 95,8 | 95,7 | 151,4 |
| Casa | conformal mondrian_padrao | 80% | 80,0 | 82,6 | 83,3 | 80,3 |
| Casa | conformal mondrian_padrao | 95% | 95,0 | 95,5 | 95,6 | 142,0 |
| Casa | conformal normalizado_local | 80% | 80,9 | 81,8 | 82,7 | 83,2 |
| Casa | conformal normalizado_local | 95% | 95,3 | 95,8 | 95,6 | 150,1 |
| Casa | linear B — predição clássico (t) | 80% | — | 83,1 | — | 93,4 |
| Casa | linear B — IC da média (NÃO é p/ um imóvel) | 80% | — | 12,0 | — | 8,803 |
| Casa | linear B — predição clássico (t) | 95% | — | 94,5 | — | 149,3 |
| Casa | linear B — IC da média (NÃO é p/ um imóvel) | 95% | — | 18,4 | — | 13,5 |
| Comercial | conformal global | 80% | 80,0 | 83,9 | 84,0 | 118,3 |
| Comercial | conformal global | 95% | 95,0 | 96,4 | 96,4 | 213,7 |
| Comercial | conformal mondrian_padrao | 80% | 79,7 | 83,9 | 84,0 | 102,1 |
| Comercial | conformal mondrian_padrao | 95% | 94,9 | 96,7 | 96,7 | 180,8 |
| Comercial | conformal normalizado_local | 80% | 81,3 | 84,6 | 84,5 | 118,9 |
| Comercial | conformal normalizado_local | 95% | 95,6 | 96,2 | 96,2 | 225,4 |
| Comercial | linear B — predição clássico (t) | 80% | — | 81,3 | — | 120,3 |
| Comercial | linear B — IC da média (NÃO é p/ um imóvel) | 80% | — | 16,6 | — | 15,5 |
| Comercial | linear B — predição clássico (t) | 95% | — | 94,2 | — | 197,4 |
| Comercial | linear B — IC da média (NÃO é p/ um imóvel) | 95% | — | 25,4 | — | 23,7 |

## 6. Grau de precisão (NBR 14653-2) — linear B no teste 2026

Amplitude do IC 80% da estimativa central em relação à própria estimativa. Faixas adotadas (NBR
14653-2:2011; **conferir no texto vigente**): grau III ≤ 30%, II ≤ 40%, I ≤ 50%.

| tipologia | amplitude IC80 mediana (%) | grau III (%) | grau II (%) | grau I (%) | grau fora (> 50%) (%) |
|---|---|---|---|---|---|
| Apartamento | 3,433 | 100,0 | 0 | 0 | 0 |
| Casa | 8,803 | 100,0 | 0 | 0 | 0 |
| Comercial | 15,5 | 93,4 | 6,602 | 0 | 0 |

Com dezenas de milhares de dados, o IC da média fica estreitíssimo e praticamente toda estimativa sai
com grau III, embora o erro típico de um imóvel individual (MdAPE acima) seja bem maior. O grau de
precisão mede a incerteza do **modelo**, não a do **preço** de um imóvel.
