# AVM DIDÁTICO — ITBI/IPTU São Paulo (Curso IBAPE-SP de IA aplicada à Engenharia de Avaliações)

Este arquivo é a especificação do projeto. Leia-o inteiro antes de começar e siga-o como fonte da verdade.
Se algo aqui se mostrar errado ao olhar os dados, avise o usuário e proponha a correção antes de mudar o rumo.

## 1. Contexto e público

- Autor/usuário: Eng. Agnaldo Calvi Benvenho, engenheiro de avaliações, professor do curso. **Não programa em Python**:
  você escreve, instala, executa, testa e corrige tudo. Nunca peça para ele editar código; dê comandos prontos quando
  precisar que ele faça algo.
- Objetivo: um AVM (Automated Valuation Model) **didático** para ilustrar os conceitos aos alunos. Clareza vale mais
  que desempenho. Código comentado em português, nomes de variáveis claros, funções curtas.
- Postura epistemológica do usuário: popperiana. Trate cada escolha de modelagem como hipótese a ser testada contra os
  dados (validação severa, fora da amostra). Se um componente não agrega (ex.: o SAR não melhora o ensemble), relate
  isso com clareza — é resultado didático, não falha a esconder.
- Tipologias: **as três** — `apartment`, `house`, `commercial`. Modelos separados por tipologia.
- Plataforma: macOS do usuário. Interface final: **Streamlit**.

## 2. Regras de trabalho

1. Ambiente: Python 3.11+ em `.venv` na raiz do projeto (use `uv` se disponível; senão `python3 -m venv`).
   Dependências fixadas em `requirements.txt`.
2. A pasta `DADOS/` é **somente leitura**. Nada é gravado nela. Intermediários vão para `cache/`.
3. `git init` na raiz; `.gitignore` excluindo `DADOS/`, `cache/`, `modelos_treinados/`, `.venv/`, `*.xlsx`.
   Commit ao fim de cada etapa concluída e testada.
4. Semente fixa (`SEED = 42`) em tudo que for aleatório.
5. Tudo deve rodar do zero com poucos comandos documentados no `README.md`.
6. Ao terminar cada fase, rode tudo de novo do zero, confira os números e resuma ao usuário em linguagem não técnica
   (o que foi feito, o que os resultados mostram, o que ficou pendente).
7. Antes de qualquer decisão difícil de desfazer ou que mude o escopo, pergunte ao usuário.

## 3. Dados disponíveis (`DADOS/`)

| Arquivo | Conteúdo |
|---|---|
| `itbi_sp_2025_train_en.csv` (.gz idêntico) | 82.187 transações ITBI pagas em 2025: 60.067 apartment, 15.940 house, 6.180 commercial. **Treino.** |
| `itbi_sp_2026_test_en.csv` | 47.810 transações pagas em 2026 (até ago/2026): 35.354 / 9.429 / 3.027. **Teste temporal.** |
| `itbi_sp_2025_level_a_en.csv` | 24.000 linhas, amostra balanceada (12k/7k/5k) usada no hackathon Prior Labs. Útil para demos rápidas. |
| `column_mapping.csv` | Mapa coluna original (PT) → coluna em inglês. |
| `quadra_fiscal_p1/p2/p3.gpkg` | Quadras fiscais do GeoSampa (≈64 mil polígonos), EPSG:31983, camada `quadra_fiscal`, geometria `ge_poligono`, campo `cd_setor_fiscal`. |
| `estacao_metro.geojson`, `estacao_trem.geojson` | 94 e 109 estações (GeoSampa), EPSG:31983, nome em `nm_estacao_metro_trem`. |
| `GUIAS DE ITBI PAGAS 2025/2026 XLS.xlsx` | Planilhas brutas da Prefeitura. Os CSVs acima já são o resultado tratado (cruzado com IPTU e geocodificado). Não usar salvo necessidade. |

Colunas principais dos CSVs (todas as linhas têm coordenadas):
- Chaves: `cadastral_key_sql` (ler como texto, zeros à esquerda), `building_group` (identifica o edifício),
  `fiscal_sector`, `sector_block_key`, `postal_code` (texto).
- Endereço: `street_name`, `street_number`, `address_unit` (complemento, ex. "AP 92 9 AND."), `neighborhood_pt` (muitos nulos — não usar como variável).
- Tipologia/uso: `property_type`, `iptu_use_code`, `iptu_use_description_pt`.
- Padrão IPTU: `iptu_standard_code` (ex. 22), `building_class_digit` (tipo), `finish_grade` (nível), `iptu_standard_description_pt`.
- Físicas: `age_years`, `built_area_m2`, `lot_area_m2`, `undivided_share` (fração ideal), `frontage_m` (testada), `reference_area_m2`.
- Localização: `x_utm`, `y_utm` (EPSG:31983), `lon`, `lat`, `dist_station_m`, `spatial_block` (0–9, blocos espaciais do hackathon — **verifique como foram definidos** antes de usá-los na validação).
- Tempo: `transaction_date`, `payment_month_sheet`, `month_index` = meses desde jan/2025 (jan/2025 = 0, fev/2025 = 1, …; negativo = antes de 2025).
- Preço: `declared_price_brl`, `ln_unit_price` (= ln(preço/área de referência) — confirmar), `assessed_ref_value_brl` (VVR), `price_to_assessed_ratio`.
- Financiamento: `is_financed`, `financing_type_pt`, `financed_amount_brl`.

## 4. Armadilhas dos dados (tratar no código E explicar no material didático)

1. **Mesmo edifício = mesma coordenada.** 49% das vendas estão em prédios com ≥5 vendas. Consequências:
   (a) validação cruzada aleatória vaza informação (vizinho de andar no treino e no teste) → usar validação por blocos
   espaciais e/ou agrupada por `building_group`, e **mostrar a diferença** em relação à aleatória;
   (b) pesos espaciais KNN com empates de distância zero → tratar explicitamente (ex.: jitter ≤ 1 m com semente fixa, documentado).
2. **Área do IPTU de apartamento** em regra inclui a área comum (mediana ≈ 102 m²). O R$/m² resultante não é comparável
   ao R$/m² de anúncio (área privativa). Avisar no app.
3. **Tendência temporal.** Árvores (CatBoost) não extrapolam `month_index` além do treino (2025); o teste é 2026.
   Estratégia: estimar um índice mensal de preços pelo modelo linear (dummies de mês ou tendência), levar os preços a uma
   data-base, treinar CatBoost/SAR na data-base e reaplicar o índice; comparar com a alternativa ingênua no teste 2026.
4. **Valor declarado ≠ valor de mercado necessariamente.** Razão preço/VVR: mediana 1,28 (p5 0,68; p95 2,28).
   Existem guias pagas em 2025/2026 com data de transação muito antiga (até 2006/2013).
   Saneamento explícito e documentado: filtrar data de transação (ex.: ≥ 2024-07-01, a confirmar com o usuário),
   remover duplicatas, áreas/preços inválidos e extremos de R$/m² por tipologia (regra objetiva, relatada com contagens).
5. **Faltam** dormitórios, vagas e andar. Extrair o **andar** de `address_unit` para apartamentos (regex: "9 AND.",
   ou primeiros dígitos do número da unidade quando ≥3 dígitos, ex. "AP 115" → 11). Medir taxa de sucesso e relatar.
6. **Variáveis que não devem entrar como explicativas por padrão:** `assessed_ref_value_brl`/`price_to_assessed_ratio`
   (é a saída de outro modelo — usar só numa variante comparativa "com VVR"), `is_financed`/`financed_amount_brl`
   (condição da transação, não atributo do imóvel — usar em análise didática: financiados vs. não financiados).

## 5. Estrutura do projeto

```
AVM EXEMPLO/
  CLAUDE.md  README.md  requirements.txt  .gitignore
  iniciar_app.command        # duplo clique no Mac (chmod +x): ativa .venv e roda streamlit
  iniciar_app.bat            # equivalente Windows (para alunos)
  DADOS/                     # somente leitura
  avm/                       # pacote Python
    config.py                # caminhos, semente, parâmetros, paradigmas por tipologia
    dados.py                 # leitura, saneamento, criação de variáveis, índice temporal
    validacao.py             # esquemas de CV (aleatória, blocos espaciais, temporal) e métricas IAAO
    modelos/linear.py  modelos/catboost_modelo.py  modelos/sar.py  modelos/ensemble.py
    intervalos.py            # predição conformal + IC clássico do linear
    explicabilidade.py       # SHAP por modelo e do ensemble
    knn.py                   # avaliação por comparáveis
    espacial.py              # pesos W, I de Moran, LISA
    geosampa.py              # WFS/WMS, cache, ficha urbanística, junção espacial
    mapas.py                 # folium, mapas de calor, camadas
    exportar.py              # KML, GeoJSON, links Google Maps/Street View
  scripts/
    01_preparar_dados.py  02_treinar_modelos.py  03_validar.py
    04_baixar_geosampa.py  05_gerar_mapas.py
  app/app.py  app/pages/...
  modelos_treinados/  cache/  relatorios/  notebooks/
```

Dependências previstas: pandas, numpy, pyarrow, scipy, scikit-learn, statsmodels, catboost, shap, libpysal, esda,
spreg, geopandas, shapely, pyproj, h3, folium, streamlit, streamlit-folium, simplekml, plotly, matplotlib, requests, jupyter.

## 6. Especificação dos componentes

### 6.1 Variável dependente e variáveis
- Alvo: `y = ln(R$/m²)` nos três modelos (mesma escala → ensemble e SHAP aditivos).
- Estimativa em R$: `exp(ŷ) × área`. Documentar que exp(ŷ) estima a mediana condicional (citar correção de Duan como nota).
- Variáveis por tipologia (ajustar após EDA, justificar no relatório):
  - apartment: ln área, padrão (tipo e nível), idade, andar, fração ideal, ln distância a estação, localização.
  - house: ln área construída, ln área de terreno, testada, padrão, idade, ln distância a estação, localização.
  - commercial: uso IPTU (categórica), ln área construída, ln área de terreno, padrão, idade, ln distância a estação, localização.
  - "localização": no linear, efeitos fixos de setor fiscal (versão B) — manter também a versão A sem localização,
    para mostrar o I de Moran dos resíduos; no CatBoost, coordenadas (+ setor como categórica); no SAR, o termo ρWy.

### 6.2 Regressão linear (statsmodels OLS)
- Relatório estilo NBR 14653-2: R², R² ajustado, F, t e p de cada regressor, VIF, gráficos de resíduos, Cook,
  normalidade (Jarque-Bera), heterocedasticidade (Breusch-Pagan), **I de Moran dos resíduos** (esda) e mapa LISA.
- Intervalos clássicos: IC 80% da estimativa central (média) e intervalo de predição 80%, via `get_prediction`.
- Grau de precisão pela amplitude do IC 80% em relação à estimativa central (faixas da NBR 14653-2 — conferir no texto vigente).

### 6.3 CatBoost
- `CatBoostRegressor` (RMSE em y), categóricas nativas (setor fiscal, código de padrão, uso), coordenadas UTM
  (opcional didático: coordenadas rotacionadas). Profundidade 6–8, lr ≈ 0,05, early stopping em validação por blocos.
- SHAP nativo: `get_feature_importance(type="ShapValues")`.

### 6.4 SAR (spatial lag)
- Modelo: `y = ρWy + Xβ + ε`, W = KNN (k = 10, padronizada na linha) sobre UTM, via libpysal.
- Estimação: `spreg.GM_Lag` (2SLS, escala para ~80 mil observações). Didático: `ML_Lag` numa subamostra (~10 mil) para comparar ρ.
- Reportar ρ, β, I de Moran dos resíduos antes (OLS) e depois (SAR), efeito total β/(1−ρ).
- Previsão fora da amostra (não nativa — implementar): para um imóvel novo, W é a média dos k vizinhos **do conjunto de
  treino**: `ŷ = xβ + ρ · média(y dos vizinhos)`. Na validação cruzada, vizinhos apenas do fold de treino.

### 6.5 Ensemble
- Previsões fora do fold (blocos espaciais) dos três modelos → meta-modelo de pesos não negativos somando 1
  (NNLS normalizado), por tipologia. Comparar com média simples. Reportar os pesos.

### 6.6 Validação
- Três esquemas: (i) aleatória, (ii) blocos espaciais / agrupada por edifício, (iii) temporal: treino 2025 → teste 2026.
- Métricas (escala R$, razão = previsto/preço declarado): MdAPE, MAPE, % dentro de ±10% e ±20%, COD, PRD
  (padrão IAAO), R² em y. Tabela por modelo × tipologia × esquema em `relatorios/validacao.md` e `.csv`.

### 6.7 Intervalos do ensemble — predição conformal
- Split conformal na escala ln usando resíduos fora do fold; níveis 80% (padrão, diálogo com a NBR) e 95%.
- Variante Mondrian (por tipologia e faixa de padrão) e/ou normalizada pela dispersão local dos resíduos.
- **Verificar a cobertura empírica no teste 2026** e relatar ("prometeu 80%, cobriu X%").
- No app, distinguir sempre: IC da estimativa central × intervalo de predição.

### 6.8 SHAP por estimativa
- Linear: exato, φⱼ = βⱼ(xⱼ − x̄ⱼ). CatBoost: nativo. SAR: parcela das características βⱼ(xⱼ − x̄ⱼ) + parcela
  "vizinhança" ρ(Wyᵢ − média(Wy)). Ensemble: φ = Σ wₘ φₘ; valor-base = Σ wₘ baseₘ.
- Agrupar dummies (ex.: todas as de setor = "localização"). Gráfico cascata em ln e convertido em % (exp(φ) − 1) e R$.
- Global: importância média |SHAP| e beeswarm por tipologia.

### 6.9 KNN por comparáveis
- Filtro rígido: mesma tipologia. Filtros opcionais: raio máximo, período, mesmo padrão, incluir/excluir mesmo edifício.
- Distância ponderada (pesos escolhidos pelo usuário em sliders 0–5):
  `d² = w_loc·(dist_m/s_loc)² + w_area·(Δln área/s_area)² + w_pad·(Δpadrão/s_pad)² + w_idade·(Δidade/s_idade)²`
  (+ terreno para casas). `s_loc` parametrizável (padrão 1.000 m); demais escalas = desvio-padrão na tipologia.
- k ajustável (5–50). Valores unitários (R$/m²) opcionalmente levados à data-base pelo índice temporal.
- Opcional: homogeneização pelos coeficientes do modelo linear (ajusta área, idade, padrão do comparável ao avaliando).
- Saneamento (regra explícita, ex. ±30% da mediana ou Chauvenet), estimativa = mediana ou média ponderada pelo inverso
  da distância, **IC 80% por t de Student** (x̄ ± t₀,₁₀;n−1 · s/√n), campo de arbítrio ±15% exibido.
- Saída: tabela (endereço, área, padrão, idade, data, R$/m², distância, peso), histograma e mapa.
- Privacidade: por padrão ocultar `address_unit` (número da unidade) na tela e nas exportações; opção para exibir.

### 6.10 GeoSampa (testado em 19/11/2026)
- WFS: `https://wfs.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wfs` (WFS 2.0.0, `outputFormat=application/json`,
  geometria `ge_poligono`, EPSG:31983). Consulta por ponto:
  `...&request=GetFeature&typeNames=geoportal:<camada>&CQL_FILTER=INTERSECTS(ge_poligono,POINT(x y))`.
- WMS: `https://wms.geosampa.prefeitura.sp.gov.br/geoserver/geoportal/wms` (no host `wfs.` o WMS está desabilitado).
- Camadas confirmadas: `zoneamento_2016_map1` (`tx_zoneamento_perimetro`; atributo cita Lei 16.402/2016 — **verificar
  se incorpora a revisão de 2024**), `pde_macroarea_lei_18209` (`nm_macroarea`, `sg_macroarea`), `distrito_municipal`
  (`nm_distrito_municipal`, `nm_regiao_05`), `lote_cidadao` (polígono do lote; setor/quadra/lote para casar com o SQL).
  Teste: R. Vinte e Cinco de Janeiro, 180 → ZEIS-3, Macroárea de Estruturação Metropolitana, distrito Bom Retiro.
- Candidatas: `eixo_ativado_decreto`, `operacao_urbana`, `subsetor_operacao_urbana`, `risco_ocorrencia_alagamento`,
  `carta_geotecnica`, `area_risco_geologico`, `pde_parque_municipal`, `zoneamento_corredor_uso`, `densidade_demografica`.
  Confirmar nomes/campos via GetCapabilities/DescribeFeatureType.
- `scripts/04_baixar_geosampa.py`: baixa as camadas (paginando `count`/`startIndex`) para `cache/geosampa/*.gpkg`.
  O app usa o cache; consulta ao vivo só como alternativa.
- Usos: (a) ficha urbanística do avaliando no app; (b) junção espacial com todas as transações e **teste de hipótese**
  de ganho preditivo (zona, macroárea, eixo, operação urbana, risco) — relatar em `relatorios/geosampa.md`.

### 6.11 Mapas
- folium + streamlit-folium. Bases: OpenStreetMap e Esri World Imagery. Camadas WMS do GeoSampa ligáveis.
- Mapas de calor pré-calculados em `scripts/05_gerar_mapas.py` (o app só lê):
  (a) observado: mediana R$/m² por hexágono H3 (res. 8, n ≥ 10) e por setor fiscal (dissolver as quadras por `cd_setor_fiscal`);
  (b) modelado: imóvel paradigma por tipologia (ex.: apartamento 70 m², padrão 2-B, 15 anos — definir em `config.py`)
      avaliado no centróide de cada quadra → "planta genérica de valores" do modelo;
  (c) resíduos do ensemble (sub/superavaliação).
- Legenda em R$/m², paleta sequencial; nota sobre área do IPTU.

### 6.12 Integração geográfica e exportação
- Mapa do avaliando: marcador do avaliando, comparáveis numerados com popup, círculo do raio, camadas GeoSampa.
- Links por ponto: Google Maps `https://www.google.com/maps/search/?api=1&query={lat},{lon}` e Street View
  `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint={lat},{lon}` (sem chave de API).
- Exportar KML (simplekml; abre no Google Earth Pro e Web) e GeoJSON/GPKG (QGIS).
- Não é possível controlar o Google Earth ao vivo pelo app; deixar isso claro no material.

### 6.13 App Streamlit (páginas = módulos do curso)
1. Início — o que é um AVM, fluxograma do pipeline, avisos sobre os dados.
2. Dados — EDA por tipologia, saneamento com contagens, mapa de pontos.
3. Modelo linear — diagnósticos, versão A × B, Moran/LISA.
4. CatBoost — importância, dependência parcial, SHAP global.
5. SAR — ρ, impactos, Moran antes/depois.
6. Ensemble e validação — tabela de métricas, pesos, aleatória × espacial × temporal, cobertura dos intervalos.
7. Avaliar imóvel — entrada por clique no mapa, SQL (busca nos dados/`lote_cidadao`) ou lat/lon; formulário de
   características; saída: valor, IC e intervalo de predição, cascata SHAP, ficha GeoSampa, mapa, exportar KML.
8. Comparáveis (KNN) — sliders de pesos, k, filtros; tabela, IC 80%, mapa, exportar KML.
9. Mapas de valor — os três mapas de calor.
10. GeoSampa — explorador das camadas e resultados do teste de ganho preditivo.
- Em cada página, um `st.expander("Conceito")` com a explicação didática. Modelos carregados com `st.cache_resource`;
  o app não treina nada.

## 7. Fases e critérios de aceite

- **Fase 1 — Modelagem e validação.** Scripts 01–03; três modelos × três tipologias + ensemble + conformal.
  Aceite: roda do zero; `relatorios/validacao.md` com tabela de métricas, pesos do ensemble, cobertura empírica no teste
  2026, comparação aleatória × espacial × temporal, efeito da correção temporal. Resumo ao usuário.
- **Fase 2 — App básico.** Páginas 1–8 (avaliação pontual, intervalos, SHAP, KNN, mapa, KML) + `iniciar_app.command`.
  Aceite: o usuário abre o app com duplo clique e avalia um imóvel de cada tipologia.
- **Fase 3 — Geografia.** Scripts 04–05, páginas 9–10, ficha urbanística, teste de ganho das camadas GeoSampa.
- **Fase 4 — Material didático.** `notebooks/01…09` espelhando as páginas, `README.md` para alunos (instalação em
  Mac e Windows), `iniciar_app.bat`; opcional: publicação no Streamlit Community Cloud.

## 8. Ao iniciar uma sessão

1. Ler este arquivo e `relatorios/` (se existir) para saber em que fase o projeto está.
2. Conferir `.venv` e dependências; criar se faltarem.
3. Retomar a fase em andamento; ao concluir, rodar do zero, commitar e resumir ao usuário.
