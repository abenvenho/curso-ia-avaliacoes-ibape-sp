# GeoSampa — camadas urbanísticas e teste de ganho preditivo

Gerado por `scripts/04_baixar_geosampa.py`. Semente = 42. Camadas baixadas do WFS do
GeoSampa (https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs) e guardadas em `cache/geosampa/`.

## Camadas usadas

| nome | camada GeoSampa | descrição |
|---|---|---|
| zoneamento | `perimetro_zona_lei_18081_24` | Zoneamento vigente (Lei 18.081/2024) |
| macroarea | `pde_macroarea_lei_18209` | Macroárea do PDE (Lei 18.209/2024) |
| distrito | `distrito_municipal` | Distrito municipal |
| eixo | `eixo_ativado_decreto` | Eixos de estruturação ativados |
| operacao_urbana | `operacao_urbana` | Operação urbana |
| risco_geologico | `area_risco_geologico` | Áreas de risco geológico (IPT) |
| alagamento | `risco_ocorrencia_alagamento` | Ocorrências de alagamento (pontos) |
| geotecnica | `carta_geotecnica` | Carta geotécnica 2024 |
| censo | `densidade_demografica` | Setores censitários (densidade e vulnerabilidade) |
| parques | `pde_parque_municipal` | Parques municipais |

**Zoneamento:** a camada `zoneamento_2016_map1`, citada no planejamento, é o zoneamento de **2016**
(Lei 16.402/2016) e **não** incorpora a revisão de 2024. Usamos `perimetro_zona_lei_18081_24`
(Lei 18.081/2024, "LPUOS vigente"), pois as vendas são de 2025–2026.

**Não baixadas:** `lote_cidadao` (1,7 milhão de lotes, consultado ao vivo só na busca por SQL do app)
e `mancha_inundacao_100` (647 mil polígonos). O risco de inundação foi representado pela distância
à ocorrência de alagamento registrada mais próxima.

Pontos de venda dentro de alguma zona: 99,9%.

## Distribuição das vendas

**Família de zona** (treino 2025, grupos com 30 ou mais vendas)

| tipologia | Família de zona | vendas | R$/m² mediano |
|---|---|---|---|
| Apartamento | ZC (centralidade) | 9.691 | 4.545 |
| Apartamento | ZCOR (corredor) | 119 | 4.898 |
| Apartamento | ZDE/ZPI (industrial) | 978 | 4.261 |
| Apartamento | ZEIS | 4.318 | 3.930 |
| Apartamento | ZEM (eixo previsto) | 2.312 | 5.128 |
| Apartamento | ZEPAM/ZEP (ambiental) | 429 | 4.228 |
| Apartamento | ZER (exclusivamente residencial) | 641 | 7.708 |
| Apartamento | ZEU (eixo) | 18.631 | 6.047 |
| Apartamento | ZM (mista) | 20.600 | 4.632 |
| Apartamento | ZMIS (mista de interesse social) | 514 | 2.342 |
| Apartamento | ZOE (ocupação especial) | 186 | 4.697 |
| Apartamento | ZPR (predominantemente residencial) | 298 | 5.943 |
| Apartamento | outras | 53 | 5.821 |
| Comercial | ZC (centralidade) | 1.044 | 3.667 |
| Comercial | ZCOR (corredor) | 38 | 5.718 |
| Comercial | ZDE/ZPI (industrial) | 178 | 4.108 |
| Comercial | ZEIS | 135 | 3.166 |
| Comercial | ZEM (eixo previsto) | 253 | 3.640 |
| Comercial | ZER (exclusivamente residencial) | 56 | 6.421 |
| Comercial | ZEU (eixo) | 1.545 | 4.950 |
| Comercial | ZM (mista) | 1.135 | 4.286 |
| Casa | ZC (centralidade) | 1.949 | 4.337 |
| Casa | ZCOR (corredor) | 153 | 5.741 |
| Casa | ZDE/ZPI (industrial) | 185 | 4.384 |
| Casa | ZEIS | 857 | 3.684 |
| Casa | ZEM (eixo previsto) | 252 | 4.533 |
| Casa | ZEPAM/ZEP (ambiental) | 76 | 4.293 |
| Casa | ZER (exclusivamente residencial) | 1.304 | 6.107 |
| Casa | ZEU (eixo) | 2.629 | 4.680 |
| Casa | ZM (mista) | 8.097 | 4.296 |
| Casa | ZMIS (mista de interesse social) | 65 | 3.061 |
| Casa | ZPR (predominantemente residencial) | 217 | 6.154 |
| Casa | outras | 39 | 4.918 |

**Macroárea** (treino 2025, grupos com 30 ou mais vendas)

| tipologia | Macroárea | vendas | R$/m² mediano |
|---|---|---|---|
| Apartamento | MCQUA | 722 | 3.222 |
| Apartamento | MEM | 18.115 | 4.974 |
| Apartamento | MQU | 15.304 | 4.218 |
| Apartamento | MRVU | 4.727 | 3.316 |
| Apartamento | MRVURA | 1.006 | 2.727 |
| Apartamento | MUC | 18.898 | 6.644 |
| Comercial | MEM | 1.995 | 3.846 |
| Comercial | MQU | 733 | 4.091 |
| Comercial | MRVU | 144 | 3.514 |
| Comercial | MUC | 1.513 | 5.181 |
| Casa | MCQUA | 734 | 4.279 |
| Casa | MEM | 2.917 | 4.452 |
| Casa | MQU | 6.493 | 4.433 |
| Casa | MRVU | 2.766 | 3.846 |
| Casa | MRVURA | 835 | 3.614 |
| Casa | MUC | 2.102 | 6.509 |

**Operação urbana** (treino 2025, grupos com 30 ou mais vendas)

| tipologia | Operação urbana | vendas | R$/m² mediano |
|---|---|---|---|
| Apartamento | OUC | 2.243 | 5.192 |
| Apartamento | OUCAB | 5.857 | 5.436 |
| Apartamento | OUCAE | 1.773 | 6.954 |
| Apartamento | OUCFL | 1.647 | 8.389 |
| Apartamento | fora | 47.252 | 4.785 |
| Comercial | OUC | 442 | 3.037 |
| Comercial | OUCAB | 414 | 4.177 |
| Comercial | OUCAE | 230 | 4.024 |
| Comercial | OUCFL | 208 | 4.978 |
| Comercial | fora | 3.141 | 4.429 |
| Casa | OUCAB | 595 | 5.293 |
| Casa | OUCAE | 223 | 4.250 |
| Casa | OUCFL | 46 | 10.238 |
| Casa | fora | 14.961 | 4.444 |

## Teste de hipótese: as camadas melhoram a previsão?

Pergunta: **além** do que o modelo já sabe pela localização (coordenadas e setor fiscal no CatBoost;
setor fiscal no linear B), a camada acrescenta informação útil para prever o preço de um imóvel que o
modelo não viu? Cada bloco é acrescentado **sozinho** ao modelo de base (e, por último, todos juntos).

Critério fixado antes de ver os resultados: o bloco **agrega** se reduzir o MdAPE em **pelo menos 4
dos 5 folds** da grade de 1 km **e** também no teste temporal 2026. Δ negativo = erro menor (ganho).

### Apartamento

| modelo | bloco acrescentado | MdAPE grade (%) | Δ médio por fold (p.p.) | folds com ganho (de 5) | MdAPE 2026 (%) | Δ 2026 (p.p.) | agrega? |
|---|---|---|---|---|---|---|---|
| Linear B | base | 18,05 | 0,00 | 0 | 17,06 | 0,00 | não |
| CatBoost | base | 15,52 | 0,00 | 0 | 13,85 | 0,00 | não |
| Linear B | zoneamento | 18,06 | -0,01 | 1 | 16,88 | -0,18 | não |
| CatBoost | zoneamento | 15,70 | 0,18 | 1 | 13,80 | -0,05 | não |
| Linear B | macroárea | 17,92 | -0,15 | 5 | 17,07 | 0,02 | não |
| CatBoost | macroárea | 15,45 | -0,07 | 3 | 13,96 | 0,11 | não |
| Linear B | eixo | 18,06 | 0,01 | 2 | 17,05 | -0,01 | não |
| CatBoost | eixo | 15,67 | 0,12 | 2 | 13,80 | -0,05 | não |
| Linear B | operação urbana | 18,03 | -0,00 | 2 | 17,03 | -0,03 | não |
| CatBoost | operação urbana | 15,73 | 0,20 | 1 | 13,90 | 0,05 | não |
| Linear B | risco | 18,04 | -0,00 | 3 | 17,06 | -0,00 | não |
| CatBoost | risco | 15,58 | 0,05 | 2 | 14,07 | 0,22 | não |
| Linear B | censo (densidade, vulnerabilidade) | 17,82 | -0,24 | 4 | 16,76 | -0,30 | **sim** |
| CatBoost | censo (densidade, vulnerabilidade) | 15,55 | 0,04 | 2 | 13,70 | -0,15 | não |
| Linear B | parques | 18,02 | -0,03 | 4 | 17,03 | -0,02 | **sim** |
| CatBoost | parques | 15,65 | 0,13 | 1 | 14,05 | 0,20 | não |
| Linear B | todas | 17,68 | -0,39 | 5 | 16,61 | -0,45 | **sim** |
| CatBoost | todas | 15,45 | -0,08 | 3 | 14,11 | 0,26 | não |
### Casa

| modelo | bloco acrescentado | MdAPE grade (%) | Δ médio por fold (p.p.) | folds com ganho (de 5) | MdAPE 2026 (%) | Δ 2026 (p.p.) | agrega? |
|---|---|---|---|---|---|---|---|
| Linear B | base | 21,93 | 0,00 | 0 | 20,72 | 0,00 | não |
| CatBoost | base | 20,31 | 0,00 | 0 | 18,79 | 0,00 | não |
| Linear B | zoneamento | 21,76 | -0,27 | 5 | 20,64 | -0,08 | **sim** |
| CatBoost | zoneamento | 20,07 | -0,18 | 4 | 18,75 | -0,04 | **sim** |
| Linear B | macroárea | 21,71 | -0,23 | 4 | 20,85 | 0,14 | não |
| CatBoost | macroárea | 20,27 | 0,01 | 1 | 19,04 | 0,25 | não |
| Linear B | eixo | 21,91 | -0,02 | 2 | 20,72 | 0,01 | não |
| CatBoost | eixo | 20,19 | -0,12 | 4 | 19,02 | 0,23 | não |
| Linear B | operação urbana | 21,95 | 0,01 | 2 | 20,71 | -0,00 | não |
| CatBoost | operação urbana | 20,31 | 0,04 | 2 | 18,91 | 0,12 | não |
| Linear B | risco | 21,94 | -0,01 | 3 | 20,74 | 0,02 | não |
| CatBoost | risco | 20,26 | -0,06 | 3 | 18,75 | -0,03 | não |
| Linear B | censo (densidade, vulnerabilidade) | 21,52 | -0,52 | 5 | 20,62 | -0,10 | **sim** |
| CatBoost | censo (densidade, vulnerabilidade) | 19,99 | -0,29 | 4 | 18,49 | -0,30 | **sim** |
| Linear B | parques | 21,91 | 0,01 | 1 | 20,75 | 0,03 | não |
| CatBoost | parques | 20,34 | 0,05 | 2 | 18,94 | 0,15 | não |
| Linear B | todas | 21,42 | -0,60 | 5 | 20,60 | -0,12 | **sim** |
| CatBoost | todas | 20,10 | -0,20 | 4 | 18,47 | -0,32 | **sim** |
### Comercial

| modelo | bloco acrescentado | MdAPE grade (%) | Δ médio por fold (p.p.) | folds com ganho (de 5) | MdAPE 2026 (%) | Δ 2026 (p.p.) | agrega? |
|---|---|---|---|---|---|---|---|
| Linear B | base | 31,50 | 0,00 | 0 | 26,63 | 0,00 | não |
| CatBoost | base | 26,16 | 0,00 | 0 | 22,62 | 0,00 | não |
| Linear B | zoneamento | 31,49 | -0,20 | 2 | 26,59 | -0,04 | não |
| CatBoost | zoneamento | 26,07 | -0,06 | 3 | 22,39 | -0,23 | não |
| Linear B | macroárea | 30,92 | -0,69 | 2 | 26,70 | 0,07 | não |
| CatBoost | macroárea | 25,95 | 0,06 | 3 | 22,32 | -0,29 | não |
| Linear B | eixo | 31,57 | 0,04 | 1 | 26,54 | -0,09 | não |
| CatBoost | eixo | 25,95 | -0,13 | 3 | 22,91 | 0,29 | não |
| Linear B | operação urbana | 31,71 | 0,29 | 1 | 26,37 | -0,26 | não |
| CatBoost | operação urbana | 26,45 | 0,25 | 3 | 22,58 | -0,04 | não |
| Linear B | risco | 31,74 | 0,29 | 0 | 26,72 | 0,09 | não |
| CatBoost | risco | 25,91 | -0,03 | 2 | 22,03 | -0,59 | não |
| Linear B | censo (densidade, vulnerabilidade) | 31,28 | -0,25 | 2 | 26,59 | -0,04 | não |
| CatBoost | censo (densidade, vulnerabilidade) | 26,39 | 0,28 | 1 | 23,19 | 0,57 | não |
| Linear B | parques | 31,63 | 0,27 | 2 | 26,65 | 0,02 | não |
| CatBoost | parques | 25,98 | -0,03 | 3 | 22,37 | -0,25 | não |
| Linear B | todas | 30,92 | -0,44 | 4 | 26,78 | 0,16 | não |
| CatBoost | todas | 26,26 | 0,16 | 3 | 22,76 | 0,14 | não |

## Conclusão

Blocos que passaram no critério: Apartamento / Linear B: censo (densidade, vulnerabilidade) (-0,24 p.p. na grade); Apartamento / Linear B: parques (-0,03 p.p. na grade); Casa / Linear B: zoneamento (-0,27 p.p. na grade); Casa / CatBoost: zoneamento (-0,18 p.p. na grade); Casa / Linear B: censo (densidade, vulnerabilidade) (-0,52 p.p. na grade); Casa / CatBoost: censo (densidade, vulnerabilidade) (-0,29 p.p. na grade).

**Tamanho do efeito.** Entre os que passaram no critério, o maior ganho médio foi de 0,60 ponto percentual de MdAPE (Casa, Linear B, bloco todas), sobre um MdAPE de 21,9%. O critério diz se o ganho é **consistente**, não se é **relevante**: ganhos de décimos de ponto não mudam o uso prático do modelo. No CatBoost, que tem a maior parte do peso do ensemble, só 3 combinação(ões) de tipologia e bloco passaram no critério.

Leitura didática: uma variável pode ser "significativa" dentro da amostra e não melhorar a previsão
fora dela. Quando a localização já está no modelo, zoneamento e macroárea repetem, em grande parte,
o que as coordenadas e o setor fiscal já contam. Hipótese para outro teste (não feito aqui): num
modelo **sem** localização (linear A), as mesmas camadas deveriam ter efeito bem maior. Hipótese
testada e registrada, mesmo quando refutada.
