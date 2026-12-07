# Microtransformer: como rodar na aula

Um GPT minúsculo baseado no nanoGPT de Andrej Karpathy (licença MIT), treinado com o texto `corpus_avaliacao.txt`.

## Para ler

O artigo que criou o transformer: VASWANI, A. et al. *Attention is all you need.* NIPS 2017.
Gratuito em https://arxiv.org/abs/1706.03762. A Equação 1 do artigo,
softmax(QKᵀ/√dₖ)V, é a que está na classe `CabecaAtencao` e gera o mapa de atenção das células 7 a 9.
O roteiro de leitura e as diferenças entre o artigo e este modelo estão no `README.md` da raiz do repositório.

## Instalação no Mac (uma vez, antes da aula)

No Terminal, dentro desta pasta:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install torch matplotlib jupyter
```

## Na aula

```bash
source .venv/bin/activate
jupyter notebook microtransformer.ipynb
```

Rode as células em ordem com Shift+Enter.

- Células 1 a 5: texto, tokenização, modelo. O modelo "antes do treino" gera ruído.
- Célula 6, treino: cerca de 3 minutos em CPU (no Mac com chip M, usa a GPU via MPS). A cada 100 passos aparecem a perda de treino, a perda de validação e uma frase gerada.
- Célula 6b: curva de perda (mostra o sobreajuste).
- Células 7 a 9, inferência: geração de texto com temperatura 0,5 e 1,0, probabilidades do próximo caractere para "O método " e os 10 sorteios, mapa de atenção.
- Célula 11: salva o modelo em `microgpt.pt`.
- Célula 12: carrega o modelo salvo e gera texto sem treinar de novo. Use `escrever("seu início de frase", temperatura=0.8)`.

## Plano B

Treine e salve (célula 11) antes da aula. Se algo falhar na hora, rode as células 1 a 4 e depois a 12.

Sem Jupyter: `python microtransformer.py` roda tudo de uma vez no Terminal.

No Google Colab: envie o `.ipynb` e o `corpus_avaliacao.txt`, e rode as células. O PyTorch já vem instalado.

## Para variar

- `USAR_MACHADO = True` treina com Dom Casmurro (precisa de internet), e o modelo generaliza melhor.
- `max_iters` controla a duração do treino. Com 200 a 300 passos, o modelo ainda não decorou o texto.
