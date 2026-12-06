# Como rodar o microtransformer no Google Colab

Arquivo: `microtransformer_colab.ipynb`. O texto de treino já está dentro do notebook, então só esse arquivo é necessário.

## 1. Abrir no Colab
1. Acesse https://colab.research.google.com e entre com uma conta Google.
2. Na janela que abre, escolha a aba **Fazer upload** e selecione `microtransformer_colab.ipynb`.
   (Se a janela não abrir: menu **Arquivo > Fazer upload de notebook**.)
3. O notebook também fica salvo no seu Google Drive, na pasta *Colab Notebooks*. Na aula, basta abrir de lá.

## 2. Ativar a GPU (opcional, recomendado)
Menu **Ambiente de execução > Alterar o tipo de ambiente de execução > GPU T4 > Salvar**.
Com GPU o treino leva menos de 1 minuto. Sem GPU leva uns 3 a 5 minutos.

## 3. Rodar
Uma célula é um bloco de código: clique nela e aperte **Shift+Enter**. Vá de cima para baixo.
Ou use **Ambiente de execução > Executar tudo**.

- Primeira célula de código (`import math, os, sys, time...`): mostra se está usando GPU ou CPU.
- Seções 1 a 4: texto, tokenização, hiperparâmetros e modelo (rápidas).
- Seção 5: o modelo sem treino escreve ruído.
- Seção 6: treinamento, com a perda e uma frase de exemplo a cada 100 passos.
- Seções 7 a 10: geração de texto, sorteio do próximo caractere, mapa de atenção e sobreajuste.
- Seção 11: salva o modelo e o navegador baixa `microgpt.pt` (se pedir, permita o download).
- Seção 12: carrega o modelo salvo e escreve texto. Troque a frase em `escrever("O método ")` ao vivo.

Na primeira execução o Colab pode avisar que o notebook não foi criado pelo Google. Clique em **Executar assim mesmo**.

## 4. Plano B na aula
O Colab apaga os arquivos quando a sessão fecha. Por isso, treine antes da aula e guarde o `microgpt.pt` baixado na seção 11.
Na aula, se faltar tempo: rode a primeira célula de código, as seções 1 a 4 e pule direto para a 12.
A seção 12 abre um botão **Escolher arquivos**: envie o `microgpt.pt` guardado e o texto aparece em segundos.
