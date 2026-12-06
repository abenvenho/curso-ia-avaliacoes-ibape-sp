# Microtransformer com Shakespeare: como rodar na aula

Um GPT minúsculo (0,8 milhão de pesos), baseado no nanoGPT de Andrej Karpathy (licença MIT), treinado com o *Tiny Shakespeare*: 1,1 milhão de caracteres das peças de Shakespeare. Depois do treino, ele escreve falas novas "no estilo" de Shakespeare, uma letra de cada vez.

O código é o mesmo da versão com o corpus de avaliações. Só o texto de treino muda. Os arquivos originais continuam na pasta e funcionam como antes.

## Arquivos

| Arquivo | Para quê |
| --- | --- |
| `microtransformer_shakespeare_colab.ipynb` | Notebook para o Google Colab (recomendado para a aula) |
| `microtransformer_shakespeare.ipynb` | Mesmo notebook, para rodar no Jupyter do Mac |
| `microtransformer_shakespeare.py` | Tudo de uma vez, no Terminal, sem Jupyter |
| `shakespeare.txt` | O texto de treino (cópia local; se faltar, o programa baixa da internet) |
| `microgpt_shakespeare.pt` | O modelo treinado. É criado na seção 11 |

## Quanto tempo leva

Medido com 1.500 passos (o padrão), num processador de 4 núcleos sem GPU: **2,5 minutos** de treino. A geração sai a cerca de 345 letras por segundo.

| Onde | Treino de 1.500 passos | Treino de 5.000 passos |
| --- | --- | --- |
| Colab com GPU T4 | menos de 1 min (estimado) | cerca de 1 a 1,5 min (estimado) |
| Colab sem GPU | cerca de 3,5 min | cerca de 11 a 12 min |
| Notebook com 4 núcleos | 2,5 min (medido) | 8 min (medido) |
| Mac com chip M | cerca de 1,5 a 3 min (estimado) | cerca de 5 a 8 min (estimado) |

Para mudar o número de passos, altere `max_iters = 1500` na seção 3.

---

## Opção A: Google Colab (recomendado)

Não precisa instalar nada. Só precisa de uma conta Google e de internet.

### Antes da aula (uma vez)

1. Acesse https://colab.research.google.com e entre com sua conta Google.
2. Na janela que abre, escolha a aba **Fazer upload** e selecione `microtransformer_shakespeare_colab.ipynb`.
   Se a janela não abrir: menu **Arquivo > Fazer upload de notebook**.
3. O notebook fica salvo no seu Google Drive, na pasta *Colab Notebooks*. Na aula, abra de lá.
4. Faça um ensaio completo (passos abaixo) e guarde o `microgpt_shakespeare.pt` que o navegador baixar na seção 11. Ele é o seu plano B.

### Na aula

1. Abra o notebook no Colab.
2. Ative a GPU: menu **Ambiente de execução > Alterar o tipo de ambiente de execução > GPU T4 > Salvar**.
   Sem GPU também funciona, só demora um pouco mais (cerca de 3,5 min de treino).
3. Clique na primeira célula de código e aperte **Shift+Enter**. Repita em cada célula, de cima para baixo.
   Ou use **Ambiente de execução > Executar tudo**.
4. Se aparecer o aviso de que o notebook não foi criado pelo Google, clique em **Executar assim mesmo**.

### O que aparece em cada seção

| Seção | O que acontece | O que comentar com a turma |
| --- | --- | --- |
| Importações | Mostra `dispositivo: cuda (Tesla T4)` ou `cpu` | Se aparece `cuda`, a GPU está ligada |
| 1. Texto de treino | Baixa o texto e mostra `1,115,394 caracteres` e o começo da peça ("First Citizen: ...") | É 230 vezes o texto de avaliações |
| 2. Tokenização | `tamanho do vocabulário: 65` e `'Romeo' -> [30, 53, 51, 43, 53]` | Cada letra vira um número. O modelo só vê números |
| 3. Hiperparâmetros | Nada aparece | Os "botões" do tamanho do modelo: 4 camadas, 4 cabeças, contexto de 64 letras |
| 4. O modelo | `816,705 pesos (parâmetros)` | Um GPT comercial tem centenas de bilhões |
| 5. Antes do treino | Letras aleatórias depois de "ROMEO:" | Sem treino, os pesos são sorteados: só ruído |
| 6. Treinamento | A cada 100 passos: perda de treino, perda de validação, segundos e uma fala gerada | A perda cai de 4,3 para cerca de 1,8. As palavras inglesas e os nomes de personagens em maiúsculas aparecem por volta do passo 1.000 a 1.500 |
| 6b. Gráfico | Curva de perda | As duas curvas descem juntas: não há sobreajuste |
| 7. Geração | Dois textos, com temperatura 0,5 e 1,0 | Temperatura baixa: mais repetitivo e "seguro". Alta: mais criativo e mais erros |
| 7b. Geração longa, ao vivo | Começa sozinha: o modelo escreve 10.000 letras (cerca de 350 linhas) a partir de "ROMEO:", e o texto vai aparecendo na tela enquanto é escrito. No seu Mac, cerca de 19 s (525 letras por segundo); no Colab, cerca de 30 a 35 s. Ela só começa depois que o treino da seção 6 termina | É assim que um LLM "digita". O estilo se mantém por páginas, mas a história não tem fio: o modelo só enxerga as últimas 64 letras |
| 8. Sorteio | As 5 letras mais prováveis depois de "my l" e 10 sorteios | Vários finais possíveis: o (*lord*, *love*), i (*liege*), a (*lady*), e (*leave*). O modelo não escolhe a mais provável: ele sorteia |
| 9. Atenção | Mapa de calor de "My good lord, I am the king" | Cada linha mostra para quais letras anteriores o modelo "olhou" |
| 10. Lição | Menor perda de validação e em que passo | Com pouco texto o modelo decora; com muito texto ele generaliza |
| 11. Salvar | Grava e baixa `microgpt_shakespeare.pt` | Permita o download se o navegador pedir |
| 12. Inferência | Carrega o modelo salvo e escreve 10.000 letras ao vivo, começando por "JULIET:" | Troque o início ao vivo, por exemplo `escrever("KING RICHARD III:", n=3000)` |

### Plano B no Colab (se faltar tempo ou a GPU não vier)

1. Rode a célula de importações e as seções 1 a 4 (leva poucos segundos).
2. Pule direto para a seção 12.
3. A seção 12 abre um botão **Escolher arquivos**: envie o `microgpt_shakespeare.pt` que você guardou no ensaio.
4. O texto começa a aparecer na hora, letra por letra.

Se a rede da sala bloquear o download do texto na seção 1, a célula abre um botão **Escolher arquivos**: envie o `shakespeare.txt` desta pasta.

---

## Opção B: Jupyter no Mac

### Antes da aula (uma vez)

No Terminal, dentro da pasta `MICROTRANSFORMER`:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install torch matplotlib jupyter
```

A instalação baixa cerca de 1 GB e leva alguns minutos. Hoje o PyTorch ainda não está instalado no seu Mac, então faça isso antes do dia da aula.

Confira se o `shakespeare.txt` está na pasta. Com ele, o notebook não precisa de internet.

### Na aula

```bash
cd caminho/da/pasta/MICROTRANSFORMER
source .venv/bin/activate
jupyter notebook microtransformer_shakespeare.ipynb
```

O navegador abre o notebook. Rode as células em ordem com **Shift+Enter**. Num Mac com chip M, a primeira célula mostra `dispositivo: mps` (a GPU do Mac).

### Sem Jupyter (Terminal)

```bash
source .venv/bin/activate
python microtransformer_shakespeare.py
```

Roda tudo de uma vez, com a geração longa aparecendo letra por letra no próprio Terminal, e salva `curva_perda_shakespeare.png`, `mapa_atencao_shakespeare.png` e `microgpt_shakespeare.pt` na pasta.

### Plano B no Mac

Treine e salve na véspera (seção 11). Na aula, rode as seções 1 a 4 e depois a 12, que carrega o `microgpt_shakespeare.pt` sem treinar de novo.

---

## Variações para a aula

- **Velocidade da escrita:** o ritmo padrão é `letras_por_segundo=525`. O mais rápido possível: `escrever_ao_vivo("ROMEO:", n=10000, letras_por_segundo=None)` (cerca de 15 s no seu Mac). Devagar, para a turma ler: `escrever_ao_vivo("JULIET:", n=3000, letras_por_segundo=50)`.
- **Por que a geração roda no CPU do Mac:** sortear uma letra por vez é trabalho pequeno demais para a GPU do Mac (MPS). Medido no seu MacBook: 670 letras por segundo no CPU contra 370 na GPU. O treino continua na GPU.
- **Treino mais longo:** `max_iters = 5000` na seção 3. O texto fica visivelmente melhor (perda de validação 1,58 contra 1,78), mas leva 3 vezes mais.
- **Comparar com o corpus de avaliações:** rode `microtransformer_colab.ipynb` (a versão original). Lá a perda de validação sobe depois do passo 200, porque o modelo decora as 5 mil letras. Aqui ela cai até o fim. É a prova de que mais dados curam o sobreajuste.
- **Outras falas iniciais:** só valem letras que existem no texto de Shakespeare (inglês, sem acentos). Personagens que aparecem no texto: ROMEO, JULIET, KING RICHARD III, MENENIUS, First Citizen. *Hamlet* não faz parte do Tiny Shakespeare. `escrever("O método ")` dá erro (`KeyError: 'é'`), porque o "é" nunca aparece no texto de treino.

## Problemas comuns

| Sintoma | Causa e solução |
| --- | --- |
| `KeyError: 'é'` (ou outra letra) | A frase inicial tem uma letra que não existe no texto de treino. Use só inglês sem acentos |
| `size mismatch` ao carregar o modelo | Você carregou um `microgpt.pt` da versão de avaliações. Use o `microgpt_shakespeare.pt` |
| `FileNotFoundError: microgpt_shakespeare.pt` | Rode a seção 11 antes da 12 (no Mac) ou envie o arquivo pelo botão (no Colab) |
| Treino muito lento no Colab | A GPU não está ativa. Veja o passo 2 de "Na aula" e rode tudo de novo |
| A geração longa (7b) não aparece aos poucos, só no fim | Você está com uma cópia antiga do notebook. Envie de novo ao Colab o `microtransformer_shakespeare_colab.ipynb` atual (versão de 03/12, 15h30) |
| O treino em CPU demora e a turma espera | A escrita longa só começa depois do treino. Para a demonstração ao vivo, reduza `max_iters` para 800 na seção 3 (cerca de 2 min no Colab sem GPU), ou use o plano B com o modelo salvo |
| `dispositivo: cpu` no Colab mesmo com GPU escolhida | A cota grátis de GPU acabou. Siga sem GPU (3,5 min) ou use o plano B |
