# Etapa 2 — Modelos ajustados e diagnósticos

Gerado por `scripts/02_treinar_modelos.py`. Semente = 42. Alvo de todos os modelos:
y = ln(R$/m²). Estimativa em R$ = e^ŷ × área. Como ŷ é a média de um logaritmo, e^ŷ estima a
**mediana** condicional do R$/m², não a média (a média seria e^ŷ × fator de correção, ex. "smearing"
de Duan). Em avaliação a mediana é a referência natural, então não aplicamos a correção.

Modelos por tipologia:
- **Linear A**: características + tendência temporal, sem localização.
- **Linear B**: A + efeito fixo de setor fiscal. O coeficiente de tempo do linear B é o índice
  usado para levar os preços à data-base (dez/2025) nos demais modelos.
- **CatBoost**: características + coordenadas (originais e rotacionadas 45°) + setor, padrão e uso
  como categorias, treinado na data-base.
- **SAR**: características + ρ·Wy (W = 10 vizinhos, padronizada na linha), treinado na data-base.
  Duas variantes de W testadas; o ensemble usa a de menor erro fora do fold.
- **Ensemble**: combinação com pesos NNLS (≥ 0, somam 1) de linear B, CatBoost e SAR, estimados
  sobre previsões fora do fold da grade de 1 km.

## Apartamento

### Regressão linear — versões A e B

| estatística | linear A | linear B |
|---|---|---|
| n (vendas) | 58.772 | 58.772 |
| k (parâmetros) | 15 | 227 |
| R² | 0,335 | 0,601 |
| R² ajustado | 0,335 | 0,600 |
| F | 2.118 | 390,8 |
| erro-padrão dos resíduos (ln) | 0,355 | 0,275 |
| Jarque-Bera (p) | 1,78e-261 | 0 |
| Breusch-Pagan (p) | 0 | 0 |
| vendas com D de Cook > 4/n | 3.226 | 2.694 |
| I de Moran dos resíduos | 0,478 | 0,230 |
| z do I de Moran | 275,0 | 132,1 |

- **Normalidade** (Jarque-Bera) e **homocedasticidade** (Breusch-Pagan) são rejeitadas, como é comum
  com dezenas de milhares de dados: os testes detectam desvios pequenos. Os gráficos abaixo mostram o
  tamanho do desvio. Por isso os intervalos do ensemble usam predição conformal, que não supõe normalidade.
- **I de Moran dos resíduos**: a versão A (sem localização) deixa muita estrutura espacial nos resíduos.
  O efeito fixo de setor (B) reduz, mas não elimina: sobra a variação **dentro** do setor, sobretudo
  entre unidades do mesmo prédio. Mapas LISA: `figuras/lisa_apartment_linear_A.png` e `figuras/lisa_apartment_linear_B.png`.

![LISA linear A](figuras/lisa_apartment_linear_A.png)
![LISA linear B](figuras/lisa_apartment_linear_B.png)

**Coeficientes do linear B** (sem os 212 efeitos de setor). "Efeito (%)" = e^β − 1:
variação no R$/m² por unidade da variável. Para variáveis em ln (área, terreno, distância) o β é uma
elasticidade: dobrar a área muda o R$/m² em (2^β − 1).

| variável | coeficiente | erro-padrão | t | p-valor | efeito (%) |
|---|---|---|---|---|---|
| const | 9,650 | 0,0220 | 438,9 | 0 | — |
| ln_area | -0,125 | 0,0043 | -29,2 | 6,41e-186 | -11,7 |
| idade | -0,0158 | 0,0002 | -64,6 | 0 | -1,566 |
| idade2 | 0,0166 | 0,0004 | 41,6 | 0 | 1,670 |
| andar | 0,0059 | 0,0002 | 29,2 | 1,30e-185 | 0,595 |
| andar_ausente | -0,0352 | 0,0058 | -6,103 | 1,05e-09 | -3,456 |
| ln_terreno | 0,0546 | 0,0035 | 15,7 | 1,62e-55 | 5,616 |
| ln_dist_estacao | -0,0460 | 0,0025 | -18,5 | 1,52e-76 | -4,494 |
| t | 7,60e-06 | 0,0003 | 0,0229 | 0,982 | 0,0008 |
| padrao[20] | 0,0345 | 0,0228 | 1,513 | 0,130 | 3,509 |
| padrao[21] | -0,0483 | 0,0055 | -8,782 | 1,65e-18 | -4,715 |
| padrao[23] | 0,122 | 0,0040 | 30,4 | 6,65e-202 | 12,9 |
| padrao[24] | 0,205 | 0,0082 | 24,9 | 1,20e-135 | 22,7 |
| padrao[25] | 0,266 | 0,0180 | 14,7 | 4,10e-49 | 30,4 |
| padrao[outros] | 0,0876 | 0,0539 | 1,626 | 0,104 | 9,158 |

Efeitos de setor fiscal (em relação ao setor de referência 085): mínimo -74%,
p5 -65%, mediana -39%, p95 11%,
máximo 54%.

**VIF** das variáveis numéricas (acima de 10 indica multicolinearidade forte; idade e idade² são
colineares por construção, o que não prejudica a previsão):

| variável | VIF |
|---|---|
| ln_area | 5,048 |
| idade | 16,6 |
| idade2 | 16,3 |
| andar | 1,233 |
| andar_ausente | 1,096 |
| ln_terreno | 5,681 |
| ln_dist_estacao | 3,356 |
| t | 1,008 |

![Resíduos linear B](figuras/residuos_apartment_linear_B.png)

### SAR (defasagem espacial)

| variante de W | estimador | ρ do 2SLS | ρ | erro-padrão de ρ | pseudo-R² | I de Moran dos resíduos | MdAPE fora do fold (%) |
|---|---|---|---|---|---|---|---|
| 10 vizinhos mais próximos (pode ser o mesmo prédio) | 2SLS | 0,636 | 0,636 | 0,0110 | 0,619 | 0,0689 | 19,3 |
| 10 vizinhos mais próximos de OUTROS prédios | 2SLS | 0,524 | 0,524 | 0,0098 | 0,536 | 0,201 | 19,0 |

Variante usada no ensemble (menor MdAPE fora do fold, regra fixada antes de ver o resultado):
**sar_outros_predios**. I de Moran dos resíduos **antes** (linear A, mesmas características, sem localização):
0,478; **depois** (SAR escolhido): 0,201.

Coeficientes e efeito total da variante escolhida (o efeito total soma o efeito direto ao
"transbordamento" pelos vizinhos):

| variável | β | efeito total β/(1−ρ) | β (%) | efeito total (%) |
|---|---|---|---|---|
| ln_area | -0,0200 | -0,0421 | -1,985 | -4,124 |
| idade | -0,0123 | -0,0259 | -1,224 | -2,554 |
| idade2 | 0,0158 | 0,0331 | 1,589 | 3,366 |
| andar | 0,0050 | 0,0105 | 0,500 | 1,052 |
| andar_ausente | -0,0109 | -0,0230 | -1,088 | -2,272 |
| ln_terreno | -0,0635 | -0,133 | -6,155 | -12,5 |
| ln_dist_estacao | -0,0478 | -0,100 | -4,669 | -9,555 |

**ML × 2SLS** (subamostra de 10.000 vendas, mesma W): ρ por máxima verossimilhança =
0,705; ρ por 2SLS = 0,808.

### CatBoost

Árvores escolhidas pelo early stopping espacial interno: 1567 (o modelo final
usa 15% a mais, treinado com todos os dados). Importância das variáveis:

| variável | importância (%) |
|---|---|
| setor | 27,0 |
| idade | 18,6 |
| ln_area | 9,892 |
| y_rot45 | 7,744 |
| x_utm | 7,292 |
| x_rot45 | 6,662 |
| y_utm | 5,871 |
| ln_terreno | 5,232 |
| ln_dist_estacao | 5,161 |
| padrao | 3,764 |
| andar | 2,717 |

### Ensemble e intervalos (calibrados na validação por grade de 1 km)

Desempenho fora do fold (grade de 1 km, 5 folds):

| modelo | MdAPE (%) | dentro de ±20% (%) | COD | R² (ln) |
|---|---|---|---|---|
| linear_A | 22,3 | 45,3 | 29,7 | 0,327 |
| linear_B | 18,1 | 54,6 | 24,7 | 0,531 |
| catboost | 15,5 | 61,5 | 21,4 | 0,631 |
| sar | 19,3 | 51,6 | 25,5 | 0,500 |
| sar_outros_predios | 19,0 | 52,4 | 25,4 | 0,504 |
| ensemble | 15,5 | 61,6 | 21,3 | 0,634 |
| media_simples | 16,5 | 59,0 | 22,4 | 0,604 |

Pesos do ensemble (NNLS, somam 1):

| modelo | peso NNLS |
|---|---|
| linear_B | 0 |
| catboost | 0,864 |
| sar_outros_predios | 0,136 |

Margens conformais (em ln; o intervalo em R$ é assimétrico: e^(ŷ−q) a e^(ŷ+q)):

| variante | nível | margem (ln) |
|---|---|---|
| global | 80% | q = 0,312 → −27% / +37% |
| global | 95% | q = 0,522 → −41% / +68% |
| mondrian_padrao | 80% | alto (3): 0,362; baixo (0-1): 0,312; medio (2): 0,298; superior (4-5): 0,446 |
| mondrian_padrao | 95% | alto (3): 0,609; baixo (0-1): 0,519; medio (2): 0,488; superior (4-5): 0,698 |
| normalizado_local | 80% | q = 1,905 × dispersão local |
| normalizado_local | 95% | q = 3,344 × dispersão local |


## Casa

### Regressão linear — versões A e B

| estatística | linear A | linear B |
|---|---|---|
| n (vendas) | 15.848 | 15.848 |
| k (parâmetros) | 16 | 215 |
| R² | 0,230 | 0,464 |
| R² ajustado | 0,229 | 0,457 |
| F | 315,4 | 63,2 |
| erro-padrão dos resíduos (ln) | 0,418 | 0,351 |
| Jarque-Bera (p) | 1,80e-29 | 4,34e-229 |
| Breusch-Pagan (p) | 1,80e-124 | 1,34e-167 |
| vendas com D de Cook > 4/n | 900 | 968 |
| I de Moran dos resíduos | 0,291 | 0,110 |
| z do I de Moran | 86,3 | 32,8 |

- **Normalidade** (Jarque-Bera) e **homocedasticidade** (Breusch-Pagan) são rejeitadas, como é comum
  com dezenas de milhares de dados: os testes detectam desvios pequenos. Os gráficos abaixo mostram o
  tamanho do desvio. Por isso os intervalos do ensemble usam predição conformal, que não supõe normalidade.
- **I de Moran dos resíduos**: a versão A (sem localização) deixa muita estrutura espacial nos resíduos.
  O efeito fixo de setor (B) reduz, mas não elimina: sobra a variação **dentro** do setor, sobretudo
  entre unidades do mesmo prédio. Mapas LISA: `figuras/lisa_house_linear_A.png` e `figuras/lisa_house_linear_B.png`.

![LISA linear A](figuras/lisa_house_linear_A.png)
![LISA linear B](figuras/lisa_house_linear_B.png)

**Coeficientes do linear B** (sem os 199 efeitos de setor). "Efeito (%)" = e^β − 1:
variação no R$/m² por unidade da variável. Para variáveis em ln (área, terreno, distância) o β é uma
elasticidade: dobrar a área muda o R$/m² em (2^β − 1).

| variável | coeficiente | erro-padrão | t | p-valor | efeito (%) |
|---|---|---|---|---|---|
| const | 11,2 | 0,0685 | 163,2 | 0 | — |
| ln_area | -0,655 | 0,0095 | -69,1 | 0 | -48,1 |
| ln_terreno | 0,301 | 0,0077 | 39,4 | 0 | 35,1 |
| ln_testada | -0,0036 | 0,0058 | -0,618 | 0,537 | -0,356 |
| em_condominio | 0,0441 | 0,0130 | 3,395 | 0,0007 | 4,512 |
| idade | -0,0145 | 0,0006 | -23,5 | 8,75e-120 | -1,440 |
| idade2 | 0,0126 | 0,0008 | 15,9 | 8,02e-57 | 1,265 |
| ln_dist_estacao | -0,0884 | 0,0068 | -13,1 | 6,49e-39 | -8,457 |
| t | -0,0008 | 0,0008 | -0,999 | 0,318 | -0,0812 |
| padrao[10] | -0,145 | 0,0136 | -10,7 | 2,08e-26 | -13,5 |
| padrao[11] | -0,102 | 0,0081 | -12,5 | 6,70e-36 | -9,692 |
| padrao[13] | 0,239 | 0,0143 | 16,8 | 1,22e-62 | 27,0 |
| padrao[14] | 0,418 | 0,0297 | 14,1 | 8,34e-45 | 52,0 |
| padrao[15] | 0,586 | 0,0539 | 10,9 | 1,96e-27 | 79,7 |
| padrao[outros] | 0,0304 | 0,0677 | 0,448 | 0,654 | 3,083 |
| uso[14] | -0,0962 | 0,0155 | -6,221 | 5,07e-10 | -9,173 |

Efeitos de setor fiscal (em relação ao setor de referência 101): mínimo -56%,
p5 -44%, mediana -19%, p95 72%,
máximo 168%.

**VIF** das variáveis numéricas (acima de 10 indica multicolinearidade forte; idade e idade² são
colineares por construção, o que não prejudica a previsão):

| variável | VIF |
|---|---|
| ln_area | 3,230 |
| ln_terreno | 2,675 |
| ln_testada | 1,998 |
| em_condominio | 2,464 |
| idade | 16,4 |
| idade2 | 16,4 |
| ln_dist_estacao | 2,943 |
| t | 1,018 |

![Resíduos linear B](figuras/residuos_house_linear_B.png)

### SAR (defasagem espacial)

| variante de W | estimador | ρ do 2SLS | ρ | erro-padrão de ρ | pseudo-R² | I de Moran dos resíduos | MdAPE fora do fold (%) |
|---|---|---|---|---|---|---|---|
| 10 vizinhos mais próximos (pode ser o mesmo prédio) | ML | 1,240 | 0,643 | 0,0076 | 0,416 | 0,0435 | 22,9 |
| 10 vizinhos mais próximos de OUTROS prédios | ML | 1,282 | 0,635 | 0,0078 | 0,407 | 0,0515 | 23,0 |

**Atenção:** o 2SLS deu ρ fora do intervalo admissível (−1, 1) — um processo "explosivo", em que o efeito total β/(1−ρ) troca de sinal. A hipótese dos instrumentos (as características dos vizinhos só afetam o meu preço através do preço deles) foi refutada por estes dados. O modelo foi reestimado por máxima verossimilhança (ML), que não usa instrumentos.

Variante usada no ensemble (menor MdAPE fora do fold, regra fixada antes de ver o resultado):
**sar**. I de Moran dos resíduos **antes** (linear A, mesmas características, sem localização):
0,291; **depois** (SAR escolhido): 0,0435.

Coeficientes e efeito total da variante escolhida (o efeito total soma o efeito direto ao
"transbordamento" pelos vizinhos):

| variável | β | efeito total β/(1−ρ) | β (%) | efeito total (%) |
|---|---|---|---|---|
| ln_area | -0,549 | -1,538 | -42,2 | -78,5 |
| ln_terreno | 0,240 | 0,674 | 27,2 | 96,2 |
| ln_testada | -0,0090 | -0,0253 | -0,900 | -2,502 |
| em_condominio | 0,0229 | 0,0641 | 2,313 | 6,618 |
| idade | -0,0130 | -0,0364 | -1,290 | -3,575 |
| idade2 | 0,0152 | 0,0425 | 1,528 | 4,342 |
| ln_dist_estacao | -0,0553 | -0,155 | -5,384 | -14,4 |

**ML × 2SLS** (subamostra de 10.000 vendas, mesma W): ρ por máxima verossimilhança =
0,626; ρ por 2SLS = 1,222.

### CatBoost

Árvores escolhidas pelo early stopping espacial interno: 878 (o modelo final
usa 15% a mais, treinado com todos os dados). Importância das variáveis:

| variável | importância (%) |
|---|---|
| ln_area | 21,2 |
| setor | 18,2 |
| ln_terreno | 9,745 |
| y_rot45 | 9,330 |
| idade | 7,919 |
| x_utm | 7,053 |
| x_rot45 | 6,946 |
| y_utm | 6,014 |
| ln_dist_estacao | 5,456 |
| ln_testada | 3,420 |
| padrao | 2,768 |
| em_condominio | 1,261 |
| uso | 0,634 |

### Ensemble e intervalos (calibrados na validação por grade de 1 km)

Desempenho fora do fold (grade de 1 km, 5 folds):

| modelo | MdAPE (%) | dentro de ±20% (%) | COD | R² (ln) |
|---|---|---|---|---|
| linear_A | 25,1 | 41,0 | 34,8 | 0,224 |
| linear_B | 21,9 | 46,1 | 30,8 | 0,395 |
| catboost | 20,3 | 49,4 | 28,8 | 0,474 |
| sar | 22,9 | 44,3 | 32,0 | 0,365 |
| sar_outros_predios | 23,0 | 44,3 | 32,0 | 0,364 |
| ensemble | 20,2 | 49,5 | 28,7 | 0,479 |
| media_simples | 20,9 | 48,1 | 29,3 | 0,458 |

Pesos do ensemble (NNLS, somam 1):

| modelo | peso NNLS |
|---|---|
| linear_B | 0,111 |
| catboost | 0,782 |
| sar | 0,106 |

Margens conformais (em ln; o intervalo em R$ é assimétrico: e^(ŷ−q) a e^(ŷ+q)):

| variante | nível | margem (ln) |
|---|---|---|
| global | 80% | q = 0,417 → −34% / +52% |
| global | 95% | q = 0,699 → −50% / +101% |
| mondrian_padrao | 80% | alto (3): 0,511; baixo (0-1): 0,452; medio (2): 0,391; superior (4-5): 0,478 |
| mondrian_padrao | 95% | alto (3): 0,778; baixo (0-1): 0,732; medio (2): 0,661; superior (4-5): 0,747 |
| normalizado_local | 80% | q = 2,005 × dispersão local |
| normalizado_local | 95% | q = 3,433 × dispersão local |


## Comercial

### Regressão linear — versões A e B

| estatística | linear A | linear B |
|---|---|---|
| n (vendas) | 4.435 | 4.435 |
| k (parâmetros) | 18 | 112 |
| R² | 0,140 | 0,396 |
| R² ajustado | 0,137 | 0,380 |
| F | 42,3 | 25,5 |
| erro-padrão dos resíduos (ln) | 0,520 | 0,441 |
| Jarque-Bera (p) | 1,96e-05 | 7,54e-09 |
| Breusch-Pagan (p) | 5,58e-69 | 3,06e-43 |
| vendas com D de Cook > 4/n | 366 | 289 |
| I de Moran dos resíduos | 0,353 | 0,161 |
| z do I de Moran | 56,6 | 25,7 |

- **Normalidade** (Jarque-Bera) e **homocedasticidade** (Breusch-Pagan) são rejeitadas, como é comum
  com dezenas de milhares de dados: os testes detectam desvios pequenos. Os gráficos abaixo mostram o
  tamanho do desvio. Por isso os intervalos do ensemble usam predição conformal, que não supõe normalidade.
- **I de Moran dos resíduos**: a versão A (sem localização) deixa muita estrutura espacial nos resíduos.
  O efeito fixo de setor (B) reduz, mas não elimina: sobra a variação **dentro** do setor, sobretudo
  entre unidades do mesmo prédio. Mapas LISA: `figuras/lisa_commercial_linear_A.png` e `figuras/lisa_commercial_linear_B.png`.

![LISA linear A](figuras/lisa_commercial_linear_A.png)
![LISA linear B](figuras/lisa_commercial_linear_B.png)

**Coeficientes do linear B** (sem os 94 efeitos de setor). "Efeito (%)" = e^β − 1:
variação no R$/m² por unidade da variável. Para variáveis em ln (área, terreno, distância) o β é uma
elasticidade: dobrar a área muda o R$/m² em (2^β − 1).

| variável | coeficiente | erro-padrão | t | p-valor | efeito (%) |
|---|---|---|---|---|---|
| const | 9,157 | 0,117 | 78,4 | 0 | — |
| ln_area | -0,317 | 0,0199 | -15,9 | 1,58e-55 | -27,2 |
| ln_terreno | 0,224 | 0,0178 | 12,6 | 8,16e-36 | 25,1 |
| idade | -0,0174 | 0,0013 | -13,3 | 2,37e-39 | -1,728 |
| idade2 | 0,0165 | 0,0016 | 10,3 | 1,17e-24 | 1,666 |
| ln_dist_estacao | -0,0611 | 0,0131 | -4,662 | 3,23e-06 | -5,931 |
| t | 0,0018 | 0,0020 | 0,900 | 0,368 | 0,178 |
| padrao[12] | -0,104 | 0,0650 | -1,594 | 0,111 | -9,849 |
| padrao[31] | -0,132 | 0,0708 | -1,866 | 0,0620 | -12,4 |
| padrao[32] | -0,154 | 0,0488 | -3,162 | 0,0016 | -14,3 |
| padrao[33] | -0,0547 | 0,0551 | -0,993 | 0,321 | -5,323 |
| padrao[42] | -0,0647 | 0,0272 | -2,374 | 0,0177 | -6,263 |
| padrao[44] | 0,123 | 0,0231 | 5,331 | 1,03e-07 | 13,1 |
| padrao[45] | 0,312 | 0,0380 | 8,218 | 2,70e-16 | 36,6 |
| padrao[outros] | 0,0270 | 0,0589 | 0,458 | 0,647 | 2,739 |
| uso[40] | 0,523 | 0,0502 | 10,4 | 3,38e-25 | 68,8 |
| uso[41] | 0,301 | 0,0264 | 11,4 | 1,41e-29 | 35,1 |
| uso[42] | 0,367 | 0,0527 | 6,964 | 3,82e-12 | 44,4 |

Efeitos de setor fiscal (em relação ao setor de referência outros): mínimo -25%,
p5 -12%, mediana 48%, p95 155%,
máximo 216%.

**VIF** das variáveis numéricas (acima de 10 indica multicolinearidade forte; idade e idade² são
colineares por construção, o que não prejudica a previsão):

| variável | VIF |
|---|---|
| ln_area | 6,785 |
| ln_terreno | 17,2 |
| idade | 18,4 |
| idade2 | 16,3 |
| ln_dist_estacao | 2,430 |
| t | 1,047 |

![Resíduos linear B](figuras/residuos_commercial_linear_B.png)

### SAR (defasagem espacial)

| variante de W | estimador | ρ do 2SLS | ρ | erro-padrão de ρ | pseudo-R² | I de Moran dos resíduos | MdAPE fora do fold (%) |
|---|---|---|---|---|---|---|---|
| 10 vizinhos mais próximos (pode ser o mesmo prédio) | 2SLS | 0,713 | 0,713 | 0,0520 | 0,383 | 0,0246 | 30,7 |
| 10 vizinhos mais próximos de OUTROS prédios | 2SLS | 0,479 | 0,479 | 0,0489 | 0,279 | 0,161 | 30,2 |

Variante usada no ensemble (menor MdAPE fora do fold, regra fixada antes de ver o resultado):
**sar_outros_predios**. I de Moran dos resíduos **antes** (linear A, mesmas características, sem localização):
0,353; **depois** (SAR escolhido): 0,161.

Coeficientes e efeito total da variante escolhida (o efeito total soma o efeito direto ao
"transbordamento" pelos vizinhos):

| variável | β | efeito total β/(1−ρ) | β (%) | efeito total (%) |
|---|---|---|---|---|
| ln_area | -0,201 | -0,385 | -18,2 | -32,0 |
| ln_terreno | 0,105 | 0,202 | 11,1 | 22,4 |
| idade | -0,0108 | -0,0208 | -1,077 | -2,057 |
| idade2 | 0,0126 | 0,0242 | 1,269 | 2,449 |
| ln_dist_estacao | -0,0858 | -0,165 | -8,221 | -15,2 |

**ML × 2SLS** (subamostra de 4.435 vendas, mesma W): ρ por máxima verossimilhança =
0,651; ρ por 2SLS = 0,723.

### CatBoost

Árvores escolhidas pelo early stopping espacial interno: 222 (o modelo final
usa 15% a mais, treinado com todos os dados). Importância das variáveis:

| variável | importância (%) |
|---|---|
| setor | 19,3 |
| uso | 13,8 |
| idade | 12,2 |
| x_rot45 | 9,047 |
| ln_area | 8,841 |
| ln_terreno | 8,261 |
| padrao | 6,367 |
| x_utm | 6,263 |
| y_utm | 6,025 |
| ln_dist_estacao | 5,054 |
| y_rot45 | 4,900 |

### Ensemble e intervalos (calibrados na validação por grade de 1 km)

Desempenho fora do fold (grade de 1 km, 5 folds):

| modelo | MdAPE (%) | dentro de ±20% (%) | COD | R² (ln) |
|---|---|---|---|---|
| linear_A | 32,5 | 31,6 | 44,8 | 0,0989 |
| linear_B | 31,5 | 33,8 | 43,6 | 0,158 |
| catboost | 26,2 | 39,1 | 38,0 | 0,341 |
| sar | 30,7 | 33,8 | 42,8 | 0,215 |
| sar_outros_predios | 30,2 | 35,1 | 41,8 | 0,226 |
| ensemble | 26,3 | 39,6 | 37,8 | 0,349 |
| media_simples | 27,8 | 38,6 | 39,0 | 0,317 |

Pesos do ensemble (NNLS, somam 1):

| modelo | peso NNLS |
|---|---|
| linear_B | 0,0232 |
| catboost | 0,787 |
| sar_outros_predios | 0,190 |

Margens conformais (em ln; o intervalo em R$ é assimétrico: e^(ŷ−q) a e^(ŷ+q)):

| variante | nível | margem (ln) |
|---|---|---|
| global | 80% | q = 0,562 → −43% / +75% |
| global | 95% | q = 0,929 → −61% / +153% |
| mondrian_padrao | 80% | alto (3): 0,481; medio (2): 0,687; superior (4-5): 0,490 |
| mondrian_padrao | 95% | alto (3): 0,789; medio (2): 1,084; superior (4-5): 0,812 |
| normalizado_local | 80% | q = 2,109 × dispersão local |
| normalizado_local | 95% | q = 3,620 × dispersão local |
