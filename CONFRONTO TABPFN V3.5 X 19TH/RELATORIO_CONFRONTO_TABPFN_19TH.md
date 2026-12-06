# Confronto TabPFN-3.5 × 19th: preços declarados de ITBI, São Paulo

*Mesmas bases, mesmas 9 variáveis e mesmo protocolo de avaliação do projeto do Hackathon da Prior
Labs ("Location, location, location"). Os modelos espaciais (OLS, SAR, XGBoost com defasagem espacial,
XGBoost geograficamente ponderado) foram deixados de fora: só os dois modelos de fundação tabular
entram aqui.*

Data da execução do 19th: 23/11/2026. Previsões do TabPFN-3.5: as do repositório do Hackathon
(set.–out./2026), reutilizadas sem alteração.

---

## 1. Resumo

| Teste | Treino | Melhor 19th | TabPFN-3.5 (zero-shot) | Veredito |
|---|---|---|---|---|
| **Um ano à frente** (2025 → 47.810 transações de 2026) | Level A (24.000) | RMSE 0,280 · MAPE 21,1 % (standard) | **RMSE 0,275 · MAPE 20,4 %** | **TabPFN vence**: 10 de 10 blocos |
| **Um ano à frente** | Base completa (82.187) | RMSE 0,276 · MAPE 20,5 % (high) | **RMSE 0,265 · MAPE 19,5 %** | **TabPFN vence**: 9 de 10 blocos |
| **Bairro nunca visto** (10 blocos, deixa-um-fora, Level A) | Level A (24.000) | **RMSE 0,378 · MAPE 30,6 % · Moran 0,312** (standard) | RMSE 0,391–0,394 · MAPE 31,9–32,2 % · Moran 0,342–0,348 | **19th vence** pelo bootstrap (6/10 blocos; Wilcoxon não significativo) |

*Vence = o IC 95 % do bootstrap por blocos da diferença agregada de RMSE (em ln) exclui zero,
mesma regra do README do Hackathon. RMSE e R² em ln(R$/m²); MAPE sobre o preço unitário.*

**Leitura em três linhas**

1. **No mercado já visto, um ano à frente, o TabPFN-3.5 é melhor.** Ele vence o 19th em todas as
   combinações de base de treino e de modo de treino. A vantagem é pequena: 0,005 em ln no Level A e 0,011 na base completa,
   comparando com o melhor modo do 19th em cada base. Ela também é consistente: o 19th tem o
   menor RMSE em no máximo 1 dos 10 blocos espaciais.
2. **Num bairro nunca visto, o 19th é melhor.** Ele erra menos que as três sementes do TabPFN-3.5
   zero-shot e que o TabPFN em modo *thinking*. Também deixa menos autocorrelação espacial nos
   resíduos (I de Moran 0,312 contra 0,342–0,348). O ganho vem dos blocos 0, 1, 4, 6 e 7, e o
   bloco 0 é o maior deles. Pelo Wilcoxon sobre os 10 blocos a diferença
   não é significativa (p = 0,11–0,23), então o resultado é favorável ao 19th mas não folgado.
3. **O ponto fraco do 19th é o tempo.** Treinado em 2025, ele extrapola a tendência de preço do
   ano para os meses de 2026 e subestima cada vez mais à medida que o mês se afasta do treino. O
   efeito cresce com a base completa e com o modo *ultra*, que é o mais fiel aos "professores".
   O TabPFN-3.5 mantém o último nível de preço observado. Ver seção 5.

---

## 2. Dados e variáveis (idênticos ao Hackathon)

- **Treino 2025:** base completa com 82.187 transações (`itbi_sp_2025_train.csv.gz`) e o Level A,
  uma amostra estratificada de 24.000 (`itbi_sp_2025_level_a.csv`).
- **Teste 2026:** 47.810 transações de janeiro a julho de 2026 (`itbi_sp_2026_test.csv`).
- **Alvo:** `ln_vu`, o ln do valor unitário declarado (R$/m²).
- **As 9 variáveis "T0"**, sem transformação e sem nenhuma engenharia espacial: área construída,
  área do terreno, idade, padrão (nível), distância à estação mais próxima, índice do mês, tipo de
  imóvel (apartamento, casa ou comercial), latitude e longitude.

Os CSVs enviados ao 19th estão em `dados/`. Antes de rodar, conferi que as linhas e os
valores-alvo batem um a um com as previsões do TabPFN do repositório (mesma ordem, mesmas
chaves SQL).

## 3. Como cada modelo foi rodado

**TabPFN-3.5.** As previsões são as do Hackathon: zero-shot, semente 42 (Leg 1 também com as
sementes 43 e 44) e *thinking* médio, todas via `tabpfn-client 0.6.0`. Nada foi re-executado.

**19th.** Usei a Training API REST (`training.19th.com/v1/fit`) e a inferência em lote
(`inference.get19th.com/.../batch`), com a chave da conta.

- **Tarefa:** regressão (`numeric_value`), alvo `ln_vu`, as mesmas 9 colunas de entrada.
- **Arquivo do modelo:** variante *Fast*, que é o padrão.
- **Modos de treino testados:** *standard* (padrão), *high* e *ultra*.
- **Como o 19th funciona, segundo a resposta da própria API:** modelos grandes ("professores")
  são ajustados com validação cruzada. Depois, uma rede compacta ("aluno") é destilada para
  imitá-los. O que se baixa e o que faz as previsões é o aluno.
- **O 19th é determinístico.** O bloco 0 da Leg 1 foi treinado duas vezes por acidente, e as
  duas rodadas deram previsões idênticas (correlação 1,0, diferença 0). Por isso não há sementes
  a variar.
- **Tempo:** cerca de 1 a 2 min por treino em *standard* e *high*, cerca de 20 min em *ultra*
  no Level A. A inferência das 47.810 linhas leva cerca de 4 s.
- **Intervalo de previsão:** o 19th devolve quantis de 10 % a 90 %. O intervalo de 80 % cobriu
  86–90 % das transações de 2026 (96 % no *ultra*), ou seja, é conservador.

**Protocolo.** Usei as funções de `src/protocol.py` do Hackathon sem modificação: as métricas, o
I de Moran com k-NN-8 sobre UTM com jitter sub-métrico, o Wilcoxon pareado sobre os 10 blocos e o
bootstrap por blocos (2.000 reamostragens, semente 42). Conferência: recalculei os números
publicados do TabPFN e eles saíram iguais (RMSE 0,2649 e Moran 0,092 na base completa; RMSE
0,3938 e Moran 0,348 na Leg 1).

## 4. Resultados

### 4.1 Leg 2: um ano à frente (treino em 2025, teste em 47.810 transações de 2026)

| Modelo | Treino | RMSE (ln) | MAPE | MdAPE | R² (ln) | Viés (ln) | Moran I |
|---|---|---|---|---|---|---|---|
| **TabPFN-3.5 zero-shot** | Level A | **0,2750** | **20,40 %** | 15,08 % | **0,622** | +0,055 | **0,122** |
| TabPFN-3.5 thinking médio | Level A | 0,2752 | 20,49 % | 15,21 % | 0,621 | +0,055 | 0,121 |
| 19th standard | Level A | 0,2800 | 21,11 % | 15,71 % | 0,608 | +0,051 | 0,135 |
| 19th high | Level A | 0,2798 | 21,05 % | 15,87 % | 0,608 | +0,055 | 0,133 |
| 19th ultra | Level A | 0,3560 | 25,49 % | 23,17 % | 0,366 | +0,197 | 0,162 |
| **TabPFN-3.5 zero-shot** | Base completa | **0,2649** | **19,48 %** | **14,27 %** | **0,649** | +0,058 | **0,092** |
| 19th standard | Base completa | 0,3027 | 22,03 % | 18,18 % | 0,542 | +0,124 | 0,120 |
| 19th high | Base completa | 0,2762 | 20,51 % | 15,78 % | 0,618 | +0,073 | 0,107 |

Comparação pareada de cada 19th com o TabPFN-3.5 zero-shot treinado na mesma base (ΔRMSE =
19th − TabPFN):

| 19th | Treino | ΔRMSE | IC 95 % | ΔMAPE (p.p.) | Blocos em que o 19th é melhor | Wilcoxon p | Veredito |
|---|---|---|---|---|---|---|---|
| standard | Level A | +0,0051 | [+0,0034; +0,0066] | +0,70 | 0/10 | 0,002 | TabPFN vence |
| high | Level A | +0,0048 | [+0,0030; +0,0069] | +0,65 | 1/10 | 0,004 | TabPFN vence |
| ultra | Level A | +0,0810 | [+0,0709; +0,0919] | +5,09 | 0/10 | 0,002 | TabPFN vence |
| standard | Base completa | +0,0378 | [+0,0319; +0,0435] | +2,54 | 0/10 | 0,002 | TabPFN vence |
| high | Base completa | +0,0113 | [+0,0087; +0,0135] | +1,02 | 1/10 | 0,004 | TabPFN vence |

RMSE (ln) por tipo de imóvel, no melhor caso de cada modelo com a base completa: apartamentos
0,229 (TabPFN) contra 0,243 (19th high); casas 0,325 contra 0,331; comerciais 0,408 contra
0,415.

### 4.2 Leg 1: bairro nunca visto (deixa um bloco de fora, Level A, 24.000 transações de 2025)

| Modelo | RMSE (ln) | MAPE | MdAPE | R² (ln) | Viés (ln) | Moran I |
|---|---|---|---|---|---|---|
| **19th standard** | **0,3784** | **30,57 %** | **21,79 %** | **0,396** | +0,038 | **0,312** |
| TabPFN-3.5 zero-shot, semente 42 | 0,3938 | 32,19 % | 22,70 % | 0,346 | +0,040 | 0,348 |
| TabPFN-3.5 zero-shot, semente 43 | 0,3914 | 31,93 % | 22,50 % | 0,354 | +0,041 | 0,342 |
| TabPFN-3.5 zero-shot, semente 44 | 0,3907 | 32,02 % | 22,43 % | 0,356 | +0,033 | 0,345 |
| TabPFN-3.5 thinking médio | 0,3889 | 31,74 % | 22,33 % | 0,362 | +0,035 | 0,342 |

| 19th standard contra | ΔRMSE | IC 95 % | ΔMAPE (p.p.) | Blocos em que o 19th é melhor | Wilcoxon p | Veredito |
|---|---|---|---|---|---|---|
| TabPFN zero-shot, semente 42 | −0,0155 | [−0,0254; −0,0032] | −1,62 | 6/10 | 0,13 | 19th vence |
| TabPFN zero-shot, semente 43 | −0,0131 | [−0,0215; −0,0030] | −1,35 | 6/10 | 0,11 | 19th vence |
| TabPFN zero-shot, semente 44 | −0,0123 | [−0,0213; −0,0018] | −1,44 | 6/10 | 0,11 | 19th vence |
| TabPFN thinking médio | −0,0106 | [−0,0185; −0,0002] | −1,17 | 5/10 | 0,23 | 19th vence (no limite) |

![ΔRMSE por bloco](resultados/analise/fig1_delta_rmse_por_bloco.png)

*Figura 1. Diferença de RMSE por bloco espacial (19th − TabPFN-3.5). Valores negativos (azul)
indicam que o 19th erra menos no bloco.*

## 5. Diagnóstico: o 19th extrapola a tendência do mês

Todas as transações de teste caem em meses posteriores ao último mês de treino (`mes_idx` 13 a
19 contra no máximo 12 no treino). O TabPFN-3.5 tem viés praticamente constante ao longo dos
meses +1 a +6 (+0,05 a +0,07): ele "segura" o último nível de preço visto. O 19th, ao contrário, leva
adiante a tendência intra-anual de 2025, e a subestimação cresce mês a mês. Com a base completa
em modo *standard*, ela chega a +0,18 em ln no sexto mês. A Figura 2 mostra isso.

O efeito piora justamente onde o 19th é mais fiel aos professores:

- **Modo *ultra*:** a perda contra os professores cai de 0,030 para 0,005, mas o RMSE de 2026
  sobe para 0,356.
- **Base completa:** mais meses de 2025 bem representados fazem a tendência ser aprendida com
  mais força.

Ou seja, a extrapolação vem do próprio ajuste, não de falha de destilação.

![Viés por mês](resultados/analise/fig2_vies_por_mes.png)

*Figura 2. Viés médio (observado − previsto) por mês de 2026, treino na base completa.*

**Teste de sensibilidade (não faz parte do protocolo).** Repeti a previsão do 19th com o mês das
transações de 2026 congelado em dezembro/2025 (`mes_idx` = 12), que é o que um avaliador faria
antes de aplicar um índice de preços:

| 19th, mês congelado | Treino | RMSE (ln) | MAPE | Viés | ΔRMSE contra TabPFN | IC 95 % | Blocos em que o 19th é melhor |
|---|---|---|---|---|---|---|---|
| standard | Level A | 0,2784 | 21,03 % | +0,046 | +0,0035 | [+0,0020; +0,0049] | 1/10 |
| high | Level A | 0,2782 | 20,95 % | +0,051 | +0,0032 | [+0,0018; +0,0050] | 2/10 |
| ultra | Level A | 0,3004 | 22,29 % | +0,121 | +0,0255 | [+0,0202; +0,0319] | 0/10 |
| standard | Base completa | 0,2726 | 20,14 % | +0,068 | +0,0077 | [+0,0052; +0,0096] | 1/10 |
| high | Base completa | **0,2678** | **19,96 %** | +0,053 | +0,0030 | [+0,0007; +0,0045] | 2/10 |

Com o mês congelado, o 19th *high* na base completa chega a 0,003 em ln do TabPFN-3.5. O IC
ainda exclui zero, mas o Wilcoxon já não é significativo (p = 0,11). O TabPFN, porém, não
recebeu o mesmo tratamento, porque suas previsões são as originais. A comparação justa desse
cenário exigiria re-rodar o TabPFN com o mês congelado.

## 6. Limitações

- **TabPFN reutilizado.** As previsões do TabPFN-3.5 vêm do Hackathon (set.–out./2026) e não
  foram re-executadas. O servidor da Prior Labs pode ter mudado desde então.
- **Leg 1 só em *standard*.** No 19th, a Leg 1 rodou apenas no modo *standard*. Os modos *high*
  e *ultra* não foram testados no bairro nunca visto.
- ***Ultra* na base completa pendente.** O treino *ultra* do 19th na base completa foi
  submetido, mas não tinha terminado quando este relatório foi fechado.
- **Só a variante *Fast*.** Usei apenas o arquivo *Fast* do 19th. *Turbo* e *Warpspeed* mudam o
  tamanho e a velocidade do modelo, não o modo de treino.
- **Métrica interna do 19th não é comparável.** O R² "cruzado" que a API do 19th reporta (64 no
  Level A, 70 na base completa) vem de validação aleatória dentro de 2025, não destes testes.
- **Nenhum modelo foi ajustado aos dados de teste.** Nenhum dos dois recebeu ajuste de
  hiperparâmetros com informação de 2026 ou dos blocos de teste.

## 7. Arquivos

| Caminho | Conteúdo |
|---|---|
| `dados/` | CSVs enviados ao 19th (treino, teste e os 10 pares da Leg 1) e o gabarito de 2026 |
| `resultados/fit_*.json` | respostas de treino do 19th (run_id, model_id, métricas internas) |
| `resultados/pred_19th_*.csv` | previsões do 19th: média, mediana, quantis de 10 % e 90 % (em ln) |
| `resultados/brutos/` | CSVs completos devolvidos pela inferência e metadados dos lotes |
| `resultados/analise/` | métricas, comparações pareadas (JSON), previsões lado a lado e figuras |
| `scripts/19th_fit.sh`, `19th_predict.sh`, `19th_leg1_step.sh`, `19th_slim.py` | treino e inferência no 19th (chave na variável `K19`) |
| `scripts/compara_19th_tabpfn.py`, `figuras.py` | análise; precisam de `protocol.py` do Hackathon |

Para reproduzir a análise:
`python scripts/compara_19th_tabpfn.py "<pasta CONFRONTO>" "<pasta HACKATHON PRIOR LABS>" resultados/analise`,
com `protocol.py` (de `HACKATHON PRIOR LABS/src`) no mesmo diretório do script ou no `PYTHONPATH`.
