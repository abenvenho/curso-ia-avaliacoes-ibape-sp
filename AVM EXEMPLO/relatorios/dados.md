# Etapa 1 — Dados: saneamento, variáveis e índice temporal

Gerado por `scripts/01_preparar_dados.py`. Semente = 42.

## 1. Saneamento

As regras são aplicadas nesta ordem; cada linha mostra quantas guias a regra removeu.
Os limites de R$/m² extremo foram calculados **no treino** e aplicados iguais ao teste.

### Treino (guias pagas em 2025)
| regra | apartment | house | commercial | total |
|---|---|---|---|---|
| Guias no arquivo | 60.067 | 15.940 | 6.180 | 82.187 |
| Transação fora de 2024-12-01 a 2025-12-31 | 96 | 19 | 6 | 121 |
| Preço, área ou coordenada inválidos | 0 | 0 | 0 | 0 |
| Duplicata exata (SQL, data, preço) | 0 | 0 | 0 | 0 |
| Venda em lote (mesmo edifício, data e preço) | 1.181 | 39 | 1.737 | 2.957 |
| Área abaixo do mínimo da tipologia | 18 | 34 | 2 | 54 |
| R$/m² extremo (mediana ± 3.5 desvios robustos) | 0 | 0 | 0 | 0 |
| Guias após saneamento | 58.772 | 15.848 | 4.435 | 79.055 |

### Teste (guias pagas em 2026, até ago/2026)
| regra | apartment | house | commercial | total |
|---|---|---|---|---|
| Guias no arquivo | 35.354 | 9.429 | 3.027 | 47.810 |
| Transação fora de 2024-12-01 a 2026-12-31 | 19 | 3 | 1 | 23 |
| Preço, área ou coordenada inválidos | 0 | 0 | 0 | 0 |
| Duplicata exata (SQL, data, preço) | 0 | 0 | 0 | 0 |
| Venda em lote (mesmo edifício, data e preço) | 630 | 38 | 663 | 1.331 |
| Área abaixo do mínimo da tipologia | 6 | 23 | 0 | 29 |
| R$/m² extremo (mediana ± 3.5 desvios robustos) | 0 | 0 | 0 | 0 |
| Guias após saneamento | 34.699 | 9.365 | 2.363 | 46.427 |

**Observações**
- **Data de transação**: corte em 2024-12-01 (decisão do usuário em 19/11/2026).
  Assim todo mês do índice tem pelo menos 600 vendas. No treino também saem as guias com transação
  posterior a 2025-12-31, que pertencem ao período de teste.
- **Vendas em lote** (mesmo edifício, mesma data, mesmo preço, 2 ou mais SQL): removidas inteiras
  (decisão do usuário). Em cerca de 30% desses lotes o preço é igual para áreas diferentes, sinal de
  preço rateado. Afetam sobretudo o **comercial** (28% das guias comerciais do treino).
- **R$/m² extremo**: limites Apartamento: R$ 1,072 a R$ 23,314/m²; Comercial: R$ 728 a R$ 25,284/m²; Casa: R$ 928 a R$ 21,610/m². A regra não removeu nada porque **os CSVs já vieram podados**:
  no treino bruto o R$/m² vai de R$ 951 a R$ 21,478 e a razão preço/VVR de
  0.30 a 4.99. Houve, portanto, um
  saneamento anterior (no preparo do hackathon) cujas regras não conhecemos. Fica registrado como limitação.
- Área de referência = área construída do IPTU em 100% das guias. Para apartamentos ela **inclui a área
  comum** (mediana ≈ 102 m²): o R$/m² daqui não é comparável ao R$/m² de anúncio (área privativa).
- `ln_unit_price` confere com ln(preço / área de referência) (diferença máxima 0,00005, arredondamento).

## 2. Resumo descritivo (treino saneado)

| tipologia | n | R$/m² mediana | R$/m² p5 | R$/m² p95 | área mediana (m²) | idade mediana | preço mediano (R$) | % financiado | preço/VVR mediana |
|---|---|---|---|---|---|---|---|---|---|
| Apartamento | 58.772 | 5.000 | 2.406 | 10.167 | 102,0 | 15,0 | 460.000 | 36,2 | 1,314 |
| Casa | 15.848 | 4.478 | 2.000 | 10.256 | 120,0 | 43,0 | 500.000 | 37,2 | 1,254 |
| Comercial | 4.435 | 4.291 | 1.754 | 12.153 | 95,0 | 27,0 | 420.000 | 7,982 | 0,911 |

## 3. O problema do "mesmo prédio"

- 46.6% das vendas estão em prédios (building_group) com 5 ou mais vendas.
- Em 64.2% dos apartamentos, os **10 vizinhos mais próximos estão
  a distância zero** (mesma coordenada = mesmo prédio). Uma validação cruzada aleatória coloca o vizinho
  de andar no treino e o imóvel no teste: o erro parece menor do que é. Ver `validacao.md`.

## 4. Os `spatial_block` do hackathon

- 99.97% das vendas estão no bloco cujo centróide é o mais próximo:
  os blocos são **agrupamentos k-means de 10 regiões** sobre as coordenadas.
- Quadras divididas entre blocos: 0; edifícios divididos: 0.
- Vendas por bloco: {0: 16711, 1: 9174, 2: 5709, 3: 6894, 4: 6698, 5: 3842, 6: 9421, 7: 7432, 8: 7820, 9: 8486}.
- São regiões grandes (19 a 50 setores fiscais cada). Deixar uma de fora é avaliar uma região **sem nenhum
  dado dela**. Por isso ficaram só como teste de estresse; a validação espacial principal usa uma
  **grade de 1000 m** em 5 folds (decisão do usuário).

## 5. Andar extraído do complemento (apartamentos, treino + teste)

Taxa de sucesso: **95.6%** dos apartamentos.

| método | vendas | % |
|---|---|---|
| numero_2dig | 45.407 | 48,6 |
| numero_3dig_predio | 22.340 | 23,9 |
| numero_3dig_regra | 11.815 | 12,6 |
| numero_4dig | 9.282 | 9,930 |
| nao_extraido | 3.488 | 3,732 |
| implausivel | 648 | 0,693 |
| explicito | 431 | 0,461 |
| terreo | 60 | 0,0642 |

Conferência: nos 411 apartamentos em que o andar está escrito por extenso **e** há número de
unidade, a regra numérica acerta **89.8%**. A regra completa está documentada em
`avm/dados.py` (função `extrair_andar`).

## 6. Índice temporal de preços

Modelo hedônico por tipologia: ln(R$/m²) explicado pelas características, pelo setor fiscal e por uma
dummy para cada mês (data-base dez/2025 = 100). A linha tracejada é a tendência log-linear
(um único coeficiente de tempo), que é a usada para **projetar** os preços de 2026.

![Índice temporal](figuras/indice_temporal.png)

| tipologia | taxa mensal (ln) | erro-padrão | variação anual (%) |
|---|---|---|---|
| Apartamento | 0,0001 | 0,0003 | 0,172 |
| Casa | -0,0009 | 0,0008 | -1,018 |
| Comercial | 0,0021 | 0,0020 | 2,571 |

Tabela mês a mês: `relatorios/indice_temporal.csv`.
