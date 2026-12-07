# IA Aplicada à Engenharia de Avaliações · IBAPE/SP

**Material de apoio aos alunos do curso** · Professores Agnaldo Calvi Benvenho e Marcos Mansour Chebib Awad

Aplicativos, notebooks, prompts e exemplos desenvolvidos para o curso *Inteligência Artificial
Aplicada à Engenharia de Avaliações* do IBAPE/SP (dezembro de 2026).

> **Aviso importante.** As ferramentas deste repositório foram **geradas com o auxílio de
> inteligência artificial** e têm finalidade **exclusivamente didática**. Podem conter erros de
> cálculo, de programação ou de interpretação normativa. Confira os resultados com uma referência
> independente antes de usá-los em qualquer trabalho. Nenhuma estimativa produzida aqui substitui
> um laudo de avaliação elaborado e assinado por profissional habilitado.

> **Uso permitido.** Os alunos podem baixar, estudar, executar e modificar todo o material para
> **estudo pessoal**. **É proibido o uso comercial**: venda, prestação de serviços, inclusão em
> produtos ou cursos pagos, ou uso em laudos e pareceres remunerados. Detalhes em
> [LICENCA.md](LICENCA.md) e [LICENSE](LICENSE) (Creative Commons BY-NC-SA 4.0).

---

## Como baixar

### ⬇ [Baixar todo o material (arquivo ZIP)](https://github.com/abenvenho/curso-ia-avaliacoes-ibape-sp/archive/refs/heads/main.zip)

Clique no link: o download começa direto. Depois, abra o ZIP (clique duplo, ou botão direito →
*Extrair tudo*). Também funciona pelo botão verde **Code → Download ZIP**, no alto desta página.
Não é preciso ter conta no GitHub.

---

## Conteúdo

| Pasta | O que é |
|---|---|
| [`APRESENTACAO_CURSO_IA_IBAPE-SP.pdf`](APRESENTACAO_CURSO_IA_IBAPE-SP.pdf) | Os slides do curso em PDF (118 slides) |
| [`APLICAÇÕES/`](APLICAÇÕES) | As oito práticas do curso: prompts, roteiros, dados fictícios e o Brain Valuer |
| [`MICROTRANSFORMER/`](MICROTRANSFORMER) | Um GPT minúsculo, treinado ao vivo, para ver por dentro como um LLM funciona |
| [`AVM EXEMPLO/`](AVM%20EXEMPLO) | Modelo automatizado de avaliação (AVM) com guias de ITBI de São Paulo: app, notebooks e relatórios |
| [`CLASSIFICADOR PADRÃO/`](CLASSIFICADOR%20PADR%C3%83O) | Classificador de padrão construtivo por fotos e descrição (estudos VEIU e IUP do IBAPE/SP) |
| [`CONFRONTO TABPFN V3.5 X 19TH/`](CONFRONTO%20TABPFN%20V3.5%20X%2019TH) | Comparação entre dois modelos de fundação tabular na previsão de preços de ITBI |
| `MONOGRAFIA REDES NEURAIS.pdf` | Monografia de 2003 (ver [Trabalhos do autor](#trabalhos-do-autor-sobre-ia)) |
| `Trabalho Cobreap XVII No 2.pdf` | Artigo do XVII COBREAP, 2013 (ver [Trabalhos do autor](#trabalhos-do-autor-sobre-ia)) |

---

## Aplicativos e exemplos

### Microtransformer (`MICROTRANSFORMER/`)

Um transformer minúsculo, baseado no nanoGPT de Andrej Karpathy (licença MIT),
que aprende a escrever caractere por caractere. Roda em poucos minutos num notebook comum, sem GPU.

- `microtransformer_shakespeare*.ipynb` e `.py`: versão usada em aula, treinada com o *Tiny
  Shakespeare* (`shakespeare.txt`). Mostra a tokenização, o modelo antes do treino (ruído), a curva de
  perda, a geração com diferentes temperaturas, as probabilidades do próximo caractere e o mapa de
  atenção. As variantes `_10mil` treinam por mais passos.
- `microtransformer*.ipynb` e `.py` com `corpus_avaliacao.txt`: a mesma rede treinada com um texto curto
  sobre avaliação de imóveis, que sobreajusta de propósito para mostrar o fenômeno.
- Versões `_colab` prontas para o Google Colab.
- `simulador_microgpt.html`: simulador interativo "Por dentro do microGPT", que abre no navegador.
- Instruções em `LEIAME.md`, `COMO_RODAR_SHAKESPEARE.md` e `COMO_RODAR_NO_COLAB.md`.

**Artigo de origem: *Attention Is All You Need*.** O artigo que apresentou a arquitetura
*transformer*, base de todos os grandes modelos de linguagem atuais (GPT, Claude, Gemini, Llama…).
Leitura gratuita no arXiv: **https://arxiv.org/abs/1706.03762** (PDF: https://arxiv.org/pdf/1706.03762).

> VASWANI, A.; SHAZEER, N.; PARMAR, N.; USZKOREIT, J.; JONES, L.; GOMEZ, A. N.; KAISER, Ł.;
> POLOSUKHIN, I. *Attention is all you need.* In: Advances in Neural Information Processing Systems 30
> (NIPS 2017). Long Beach, 2017. arXiv:1706.03762.

Roteiro de leitura sugerido: a seção 3 (arquitetura), as Figuras 1 e 2 e a Equação 1,
$\text{Atenção}(Q,K,V)=\text{softmax}\left(QK^\top/\sqrt{d_k}\right)V$. Essa equação é a mesma
implementada na classe `CabecaAtencao` do microtransformer. Ela gera o mapa de atenção mostrado em aula.

O microtransformer é uma versão simplificada da arquitetura do artigo:

| Elemento | Artigo (2017) | Microtransformer |
|---|---|---|
| Estrutura | Codificador + decodificador (tradução) | Só decodificador, como os GPTs |
| Atenção | Multi-cabeça, escalada por $\sqrt{d_k}$ | Igual, com máscara causal (só olha para trás) |
| Posição dos tokens | Senoides fixas | Embedding de posição aprendido |
| Normalização | Depois de cada subcamada | Antes de cada subcamada (*pre-LN*) |
| Ativação da MLP | ReLU | GELU |
| Tamanho | 6 + 6 blocos, 512 dimensões, 8 cabeças | 4 blocos, 128 dimensões, 4 cabeças |

### AVM didático com dados de ITBI (`AVM EXEMPLO/`)

Modelo automatizado de avaliação para apartamentos, casas e imóveis comerciais em São Paulo, construído
com as guias de ITBI de 2025 e 2026 cruzadas com o cadastro do IPTU. Combina regressão linear
(NBR 14653-2), CatBoost e modelo espacial SAR num *ensemble*, com intervalos de predição conformais,
validação fora da amostra (espacial e temporal), explicação das estimativas (SHAP), avaliação por
comparáveis, mapas de valor e camadas do GeoSampa.

- `app/`: aplicativo Streamlit com dez páginas, cada uma com um quadro "Conceito".
- `notebooks/01…09`: o mesmo conteúdo em código comentado, com perguntas "Para pensar".
- `relatorios/`: resultados de dados, modelos, validação e GeoSampa.
- **App na internet, sem instalar nada:** https://avm-didatico-ibape.streamlit.app
- Instalação e roteiro de estudo no `README.md` da pasta. Os dados brutos (`DADOS/`) não estão neste
  repositório: são fornecidos à parte pelo professor.

### Classificador de padrão construtivo (`CLASSIFICADOR PADRÃO/`)

Enquadra uma edificação num padrão construtivo a partir de **fotos, descrição ou ambos**, seguindo as
rubricas dos estudos *Valores de Edificações de Imóveis Urbanos* (VEIU) e *Índice de Unidades
Padronizadas* (IUP) do IBAPE/SP. Um modelo de IA lê cada atributo, o padrão sai por votação ponderada e
um "auditor" tenta refutar o resultado.

- `classificador_padrao_VEIU_IUP.html`: versão que abre direto no navegador.
- `app_streamlit/`: versão em Python, que funciona com vários provedores (OpenAI, Anthropic, Gemini,
  modelos locais via Ollama ou LM Studio) ou em modo manual, copiando e colando no chat de sua
  assinatura. Instruções no `README.md` da pasta.
- `PACOTE_ALUNOS/classificador_padrao_alunos.zip`: pacote pronto, sem chaves de API.

### Confronto TabPFN-3.5 × 19th (`CONFRONTO TABPFN V3.5 X 19TH/`)

Compara dois modelos de fundação tabular na previsão de preços declarados de ITBI em São Paulo, com as
mesmas bases e o mesmo protocolo do repositório *Location, location, location*. Testa a previsão um ano
à frente e em bairros nunca vistos. Relatório em `RELATORIO_CONFRONTO_TABPFN_19TH.md`; scripts em
`scripts/`; métricas e figuras em `resultados/`.

### Práticas do curso (`APLICAÇÕES/`)

Feitas ao vivo com os alunos. O índice está em `APLICAÇÕES/00_LEIAME.md`.

| Pasta | Prática |
|---|---|
| `01_SKILL-EAD` | Prompt para criar uma *skill* de análise exploratória de dados de mercado e prompt para usá-la |
| `02_PROJETO_REVISAO_LAUDO` | Projeto de revisão de laudo com IA: estrutura de pastas, instruções do projeto, prompt de análise e um laudo fictício de galpão industrial com planilha de elementos |
| `03_MCP_QGIS_FREECAD` | Roteiro para conectar a IA ao QGIS e ao FreeCAD via MCP e prompts para locar imóveis no mapa |
| `04_ARTEFATO_REGRESSAO` | Construção, por etapas, de um aplicativo de regressão linear múltipla em HTML que roda sem internet; inclui um relatório de exemplo |
| `05_PDF_PARA_MARKDOWN` | Conversão de um laudo rural fictício de PDF para Markdown, com a referência gerada pelo MarkItDown |
| `06_COLETA_PORTAIS` | Coleta de ofertas de salas comerciais em portais (Higienópolis, Angélica, Consolação) e o resultado completo: planilhas, análise exploratória, regressão, mapa da amostra, krigagem dos resíduos e projeto QGIS |
| `07_ROSS_HEIDECKE` | Fotos de três imóveis e a tabela de Ross-Heidecke, para exercitar o enquadramento do estado de conservação com IA |
| `08_BRAIN_VALUER` | Instaladores do Brain Valuer para Mac e Windows (ver abaixo) |

### Brain Valuer (`APLICAÇÕES/08_BRAIN_VALUER/`)

Aplicativo de computador, para Mac e Windows, que constrói **modelos de avaliação por redes neurais
artificiais e por regressão linear** a partir de uma planilha de dados de mercado. Foi desenvolvido pela
BP Avaliações e Perícias com auxílio de IA e funciona sem internet: os modelos ficam gravados no próprio
computador.

O que ele faz:

- **Carrega a amostra** de uma planilha Excel e faz a análise exploratória (estatísticas, gráficos,
  multicolinearidade por VIF).
- **Treina redes neurais** (perceptron multicamadas) com escolha da topologia, busca automática de
  arquiteturas, validação cruzada, *ensemble* de redes, regularização (*weight decay*), poda de
  conexões e aumento de dados (*data augmentation*). Mostra a curva de perda, a topologia e as
  **equações explícitas da rede**, e a contribuição de cada variável.
- **Ajusta regressão linear múltipla** com transformações (inclusive Box-Cox) e os testes usuais:
  normalidade dos resíduos (Jarque-Bera), homocedasticidade (Breusch-Pagan), autocorrelação
  (Durbin-Watson) e resíduos padronizados.
- **Estima o valor** do imóvel avaliando com **intervalo de confiança**, metodologia que vem do artigo
  do autor no XVII COBREAP (2013), e compara rede e regressão no mesmo imóvel.
- Permite retreinar, comparar versões do modelo e **exportar relatórios em PDF** e as equações em texto.

Instalação: no **Mac**, arraste `Mac/Brain Valuer.app` para a pasta Aplicativos (se o macOS bloquear,
clique com o botão direito → **Abrir** → **Abrir**). No **Windows**, rode
`Windows/Brain Valuer_1.0.0_x64-setup.exe` ou o `.msi` (se o SmartScreen avisar, "Mais informações" →
"Executar assim mesmo").

---

## Trabalhos do autor sobre IA

**BENVENHO, A. C.; CESTARI, R. B.** *Avaliação de imóveis: um estudo comparativo entre regressão
linear múltipla e redes neurais artificiais.* Monografia (Especialização em Engenharia de Avaliações de
Bens e Perícias), Universidade do Oeste Paulista, CEDET e IBAPE, Presidente Prudente, 2003.
Arquivo: [`MONOGRAFIA REDES NEURAIS.pdf`](MONOGRAFIA%20REDES%20NEURAIS.pdf).

**BENVENHO, A. C.** *Estimativa de intervalo de confiança em redes neurais artificiais.* XVII COBREAP,
Congresso Brasileiro de Engenharia de Avaliações e Perícias, IBAPE/SC, Florianópolis, 2013. Propõe o
cálculo do intervalo de confiança do valor estimado por uma rede neural, tratando a rede como uma
regressão não linear múltipla. **Premiado como melhor trabalho do congresso.**
Arquivo: [`Trabalho Cobreap XVII No 2.pdf`](Trabalho%20Cobreap%20XVII%20No%202.pdf).

---

## Outros repositórios do autor

Todos abertos, com dados, código e, quando houver, artigo, apresentação e aplicativo.

| Repositório | Conteúdo |
|---|---|
| [kan-sr-upav2026](https://github.com/abenvenho/kan-sr-upav2026) | **KAN + regressão simbólica na avaliação de imóveis.** Redes Kolmogorov–Arnold destiladas numa equação fechada por regressão simbólica (PySR), comparadas com OLS Box-Cox e redes MLP em 15.000 transações. XL Congresso Pan-Americano de Avaliação, UPAV 2026, Madri. Base, scripts, pesos treinados, artigo, slides e aplicativo. |
| [caprate-upav2026](https://github.com/abenvenho/caprate-upav2026) | **Cap rates de escritórios por combinação de especialistas.** Ridge, árvore de regressão e rede MLP combinadas por *stacking* para estimar a taxa de capitalização de 247 escritórios corporativos em São Paulo (2022–2026). Com Osório Accioly Gatto, UPAV 2026, Madri. |
| [tabpfn-itbi-sp](https://github.com/abenvenho/tabpfn-itbi-sp) | **Location, location, location.** TabPFN-3.5, que recebe latitude e longitude como colunas comuns, contra modelos espaciais (SAR, XGBoost com defasagem espacial, XGBoost geograficamente ponderado) em 130 mil preços de ITBI de São Paulo. Hackathon TabPFN-3.5 da Prior Labs. App e vídeo. |
| [tabpfn-bluebook-bulldozers](https://github.com/abenvenho/tabpfn-bluebook-bulldozers) | **As is, where is.** TabPFN-3.5 aplicado à tabela crua do desafio *Blue Book for Bulldozers* (Kaggle), contra um LightGBM com a engenharia de atributos de 2013, com hipóteses pré-registradas. Avaliação de máquinas em leilão. Artigo, slides, app e vídeo. |
| [avm-didatico-ibape](https://github.com/abenvenho/avm-didatico-ibape) | Versão publicada do app do AVM didático deste curso (https://avm-didatico-ibape.streamlit.app). |
| [valor-shopping-centers-ibape](https://github.com/abenvenho/valor-shopping-centers-ibape) | App didático de valor de shopping centers por transações 2020–2026: amostra, modelos e testes da NBR 14653-2, comparação de 30 algoritmos e calculadora. |
| [curso-avaliacao-maquinas-equipamentos](https://github.com/abenvenho/curso-avaliacao-maquinas-equipamentos) | Material do curso de Avaliação de Máquinas, Equipamentos, Instalações e Complexos Industriais (IBAPE/PR): slides e artigos do autor no COBREAP. |

---

## Créditos e material de terceiros

- **nanoGPT**, de Andrej Karpathy (licença MIT), base do microtransformer.
- **Tiny Shakespeare**, texto de domínio público.
- ***Attention Is All You Need*** (Vaswani et al., 2017): citado e indicado por link para o arXiv. O PDF
  não é redistribuído aqui, porque a licença do arXiv para esse artigo não permite.
- **VEIU e IUP**: estudos do IBAPE/SP, usados como base técnica do classificador.
- **Guias de ITBI e GeoSampa**: dados públicos da Prefeitura de São Paulo.
- Laudos, endereços e amostras das práticas 02 e 05 são **fictícios**.

O material de terceiros segue a licença do respectivo titular; a licença deste repositório cobre apenas
o conteúdo produzido pelos professores do curso.
