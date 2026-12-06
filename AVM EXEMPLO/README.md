# AVM didático — ITBI/IPTU São Paulo

Modelo automatizado de avaliação (AVM) para o curso IBAPE-SP de Inteligência Artificial aplicada à
Engenharia de Avaliações. São três tipologias (apartamento, casa, comercial) e três modelos (regressão
linear, CatBoost, SAR), combinados num ensemble. O projeto tem intervalos de predição conformais,
validação fora da amostra (espacial e temporal), comparáveis, mapas de valor e camadas do GeoSampa.

A especificação está em `CLAUDE.md`. Os resultados estão em `relatorios/`.

**App na internet (sem instalar nada):** https://avm-didatico-ibape.streamlit.app

---

# Para os alunos

## O que você vai precisar

- Um computador com **Mac** ou **Windows**, cerca de **3 GB livres** e internet na instalação.
- A pasta do projeto **com a subpasta `DADOS/`** (fornecida pelo professor; os dados não estão no git).
- Nenhum conhecimento de programação para usar o app. Para os notebooks, noções de Python ajudam.

O ambiente Python é criado **fora** da pasta do projeto, em `.venvs/avm-ibape` na sua pasta de
usuário. Assim, OneDrive, Dropbox ou Google Drive não tentam sincronizar milhares de arquivos.

## Instalação no Mac (uma vez só)

Abra o **Terminal** (Aplicativos → Utilitários) e rode, um de cada vez:

1. Instalar o `uv` (gerenciador de Python):

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

2. Feche e abra o Terminal de novo. Crie o ambiente com Python 3.12 (o `uv` baixa o Python se faltar):

```bash
uv venv -p 3.12 ~/.venvs/avm-ibape
```

3. Entre na pasta do projeto (arraste a pasta para a janela do Terminal depois de digitar `cd `) e
   instale as bibliotecas:

```bash
uv pip install -p ~/.venvs/avm-ibape/bin/python -r requirements.txt
```

## Instalação no Windows (uma vez só)

Abra o **PowerShell** (menu Iniciar → "PowerShell") e rode, um de cada vez:

1. Instalar o `uv`:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

2. Feche e abra o PowerShell de novo. Crie o ambiente com Python 3.12:

```powershell
uv venv -p 3.12 $env:USERPROFILE\.venvs\avm-ibape
```

3. Entre na pasta do projeto (`cd "caminho\da\pasta"`) e instale as bibliotecas:

```powershell
uv pip install -p $env:USERPROFILE\.venvs\avm-ibape\Scripts\python.exe -r requirements.txt
```

## Usar

| O quê | Mac | Windows |
|---|---|---|
| **App** (navegador, `http://localhost:8501`) | duplo clique em `iniciar_app.command` | duplo clique em `iniciar_app.bat` |
| **Notebooks** (Jupyter) | duplo clique em `iniciar_notebooks.command` | duplo clique em `iniciar_notebooks.bat` |

Na primeira vez, o atalho do app **treina os modelos** e baixa as camadas do GeoSampa. Num notebook
comum isso leva de 30 a 60 minutos e precisa de internet. Das vezes seguintes, o app abre em
segundos. Para encerrar, feche a janela preta (Terminal ou Prompt).

- **Mac:** se aparecer "não pode ser aberto porque é de um desenvolvedor não identificado", clique
  com o botão direito no arquivo → **Abrir** → **Abrir**. Se o macOS pedir acesso à pasta, aceite.
- **Windows:** se o SmartScreen avisar, clique em "Mais informações" → "Executar assim mesmo".

## Roteiro de estudo: app e notebooks

Cada página do app tem um quadro **Conceito** com a explicação. Os notebooks mostram, em código
comentado, como cada resultado é calculado, e terminam com perguntas "Para pensar".

| Tema | Página do app | Notebook |
|---|---|---|
| O que é um AVM; avisos sobre os dados | 1. Início | — |
| Dados, saneamento, andar, índice temporal | 2. Dados | `01_dados` |
| Regressão linear (NBR 14653-2), Moran | 3. Modelo linear | `02_regressao_linear` |
| CatBoost, SHAP, dependência parcial | 4. CatBoost | `03_catboost` |
| SAR (preço dos vizinhos), 2SLS × ML | 5. SAR | `04_sar` |
| Validação, ensemble, intervalos conformais | 6. Ensemble e validação | `05_ensemble_validacao` |
| Avaliar um imóvel, SHAP, KML | 7. Avaliar imóvel | `06_avaliar_imovel` |
| Método comparativo (KNN), IC t de Student | 8. Comparáveis | `07_comparaveis` |
| Mapas de valor, planta genérica | 9. Mapas de valor | `08_mapas_valor` |
| GeoSampa e teste de hipótese | 10. GeoSampa | `09_geosampa` |

## Problemas comuns

| Sintoma | O que fazer |
|---|---|
| "Ambiente Python não encontrado" | Refaça a instalação (passos 2 e 3). |
| A página diz "Os modelos ainda não foram treinados" | Feche e abra de novo pelo atalho: ele treina. |
| Páginas 9 e 10 vazias | Faltou internet ao baixar o GeoSampa. Abra de novo pelo atalho com internet. |
| Camadas do GeoSampa não aparecem no mapa | São servidas pela Prefeitura em tempo real: precisa de internet. |
| A porta 8501 está ocupada | Já há um app aberto: use a aba do navegador que já existe ou feche a outra janela. |

---

# Para o professor

## Estado

| Fase | Conteúdo | Situação |
|---|---|---|
| 1 | Modelagem e validação (scripts 01–03) | concluída |
| 2 | App Streamlit (páginas 1–8) e atalho de duplo clique | concluída |
| 3 | Geografia: GeoSampa (scripts 04–05), mapas de valor, páginas 9–10, ficha urbanística | concluída |
| 4 | Notebooks 01–09, README para alunos, atalhos Windows | concluída |

## Rodar tudo do zero

Na pasta do projeto, em ordem (no Mac, `requirements-lock.txt` reproduz exatamente as versões testadas):

```bash
~/.venvs/avm-ibape/bin/python scripts/01_preparar_dados.py
```

```bash
~/.venvs/avm-ibape/bin/python scripts/02_treinar_modelos.py
```

```bash
~/.venvs/avm-ibape/bin/python scripts/03_validar.py
```

```bash
~/.venvs/avm-ibape/bin/python scripts/04_baixar_geosampa.py
```

```bash
~/.venvs/avm-ibape/bin/python scripts/05_gerar_mapas.py
```

Tempo num Mac com chip M (18 núcleos): 01 ≈ 15 s, 02 ≈ 7 min, 03 ≈ 11 min, 04 ≈ 5 min (download de
~115 MB + teste de ganho), 05 ≈ 30 s. A maior parte é o SAR das casas, reestimado por máxima
verossimilhança. Para reexecutar os notebooks e gravar as saídas:

```bash
cd notebooks && ~/.venvs/avm-ibape/bin/jupyter nbconvert --to notebook --execute --inplace 0*.ipynb
```

## Publicar o app na nuvem (Streamlit Community Cloud)

Decisões de 19/11/2026: app **público**, sem número da unidade e sem SQL; repositório **público**
só com o app: https://github.com/abenvenho/avm-didatico-ibape (sem o histórico deste projeto, sem
notebooks, sem CLAUDE.md; commits com o e-mail "noreply" do GitHub).

**Endereço do app publicado:** https://avm-didatico-ibape.streamlit.app

Para atualizar o app publicado depois de mudar código ou retreinar:

```bash
~/.venvs/avm-ibape/bin/python scripts/06_preparar_implantacao.py
```

```bash
~/.venvs/avm-ibape/bin/python scripts/07_montar_publicacao.py
```

```bash
cd publicacao && git add -A && git commit -m "Atualiza o app" && git push
```

O Streamlit Community Cloud republica sozinho a cada envio. Na nuvem não existem `DADOS/` nem
`cache/`: o app detecta isso (`config.MODO_NUVEM`) e usa o pacote `implantacao/`. As bibliotecas da
nuvem estão em `app/requirements.txt`. Memória medida numa cópia "nuvem" depois de abrir as 10
páginas: ~790 MB (plano gratuito: 690 MB garantidos, até 2,7 GB). O app dorme após 12 h sem acesso;
o primeiro acesso depois disso leva cerca de um minuto.

## O que cada etapa produz

| Etapa | Saída |
|---|---|
| 01 — preparar dados | `cache/dados_*.parquet`, `relatorios/dados.md` (saneamento, andar, índice temporal) |
| 02 — treinar modelos | `modelos_treinados/<tipologia>/`, `relatorios/modelos.md` (diagnósticos NBR, SAR, pesos) |
| 03 — validar | `relatorios/validacao.md` e `.csv` (métricas IAAO, esquemas, cobertura dos intervalos) |
| 04 — GeoSampa | `cache/geosampa/*.gpkg`, `relatorios/geosampa.md` e `geosampa_ganho.csv` (teste de ganho) |
| 05 — mapas | `cache/mapas/*.geojson`, `relatorios/figuras/pgv_*.png` (planta genérica do modelo) |
| 06 — pacote para a nuvem | `implantacao/` (dados enxutos sem SQL/unidade, modelos, mapas, setores, GeoSampa simplificado) |
| 07 — pasta pública | `publicacao/` (repositório git do app publicado; ignorado aqui) |

## Estrutura

```
avm/                 pacote Python
  config.py          todos os parâmetros e decisões (semente, cortes, validação, paradigmas)
  dados.py           leitura, saneamento, variáveis, andar, índice temporal
  validacao.py       esquemas de validação cruzada e métricas IAAO
  intervalos.py      predição conformal (global, Mondrian, normalizada)
  espacial.py        vizinhos, matriz W, I de Moran, LISA
  modelos/           linear.py, catboost_modelo.py, sar.py, ensemble.py
  localizacao.py     coordenadas → setor/quadra fiscal e distância à estação
  avaliacao.py       avaliação de imóveis (valor, intervalos, SHAP)
  explicabilidade.py SHAP do linear, CatBoost, SAR e ensemble
  knn.py             avaliação por comparáveis
  mapas.py, exportar.py   folium, WMS, mapas de calor, KML, GeoJSON, links Google Maps/Street View
  geosampa.py        WFS/WMS do GeoSampa, cache, ficha urbanística, junção espacial, busca de lote
scripts/             01–03 (modelagem), 04–05 (geografia)
app/                 app.py (entrada) e paginas/1…10
notebooks/           01…09 (material didático, com saídas gravadas)
iniciar_app.command / .bat, iniciar_notebooks.command / .bat   atalhos de duplo clique
relatorios/          resultados em Markdown, CSV e figuras
DADOS/               dados originais (somente leitura, fora do git)
cache/, modelos_treinados/   gerados pelos scripts (fora do git)
```

## Decisões registradas (19/11/2026)

- Corte da data de transação em 01/12/2024; no treino, transações até 31/12/2025.
- Vendas em lote (mesmo edifício, data e preço, 2 ou mais imóveis) removidas inteiras.
- Validação espacial principal por grade de 1 km em 5 folds; as 10 regiões do hackathon só como
  teste de estresse.
- Ambiente em `~/.venvs/avm-ibape`, fora do OneDrive.

## Decisões técnicas tomadas pelos dados (testadas fora da amostra)

- **Andar**: regra de extração escolhida por acerto contra os complementos que trazem o andar por
  extenso (91% nos números de 3 dígitos; a regra "dois primeiros dígitos" acertava 77%).
- **SAR das casas**: o 2SLS deu ρ ≈ 1,24 (inadmissível). Regra: se ρ do 2SLS sair de (−1, 1), reestimar
  por máxima verossimilhança. Só as casas caíram nessa regra.
- **Matriz W do SAR**: duas variantes (10 vizinhos; 10 vizinhos de outros prédios); o ensemble usa a de
  menor erro na grade de 1 km.
- **Zoneamento**: o CLAUDE.md citava `zoneamento_2016_map1`, que é o zoneamento de 2016. O GeoSampa
  publica o vigente (Lei 18.081/2024) em `perimetro_zona_lei_18081_24`, usado aqui. Pontos na via ou
  em praça recebem a zona mais próxima (até 50 m).
- **Cadastro de lotes** (`lote_cidadao`, 1,7 milhão de lotes): consultado ao vivo só na busca por SQL,
  não baixado. A mancha de inundação (647 mil polígonos) também não; o risco de alagamento entra
  pela distância à ocorrência registrada mais próxima.
- **Camadas urbanísticas no modelo**: testadas (`relatorios/geosampa.md`) mas **não** incorporadas aos
  modelos de produção; os ganhos foram de décimos de ponto percentual.
- **Pasta das páginas**: `app/paginas/` (e não `app/pages/`), porque com `pages/` o Streamlit mostra
  um menu automático com nomes errados ao abrir uma URL direta.
