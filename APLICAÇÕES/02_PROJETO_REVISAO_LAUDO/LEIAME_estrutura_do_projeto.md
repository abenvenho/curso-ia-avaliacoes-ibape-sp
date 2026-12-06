# Prática 2 · Projeto de revisão de laudo

**Habilidades 5 (curar fontes e criar ativos), 9 (verificar) e 10 (responder pelo resultado).**
A montagem do projeto entra no bloco 3 e a análise do laudo no bloco 5.

## Estrutura da pasta

```
02_PROJETO_REVISAO_LAUDO/
├── 01_NORMAS/            NBR 14653-1 e 14653-2 (e a parte 3 ou 5, se o laudo for rural ou de M&E)
├── 02_OBRA_REFERENCIA/   uma obra de engenharia de avaliações (livro ou apostila, em PDF)
├── 03_LAUDO/             laudo fictício (PDF) + planilha da amostra (.xlsx)
├── 04_SAIDAS/            parecer de revisão e tabela de apontamentos gerados em aula
├── INSTRUCOES_DO_PROJETO.md     texto que vai no campo "Instruções" do projeto
├── PROMPT_analise_do_laudo.md   prompt usado em aula
└── PROMPT_gerar_laudo_ficticio.md   uso do professor (preparar o laudo com erros)
```

**Atenção às normas:** as NBR são documentos licenciados pela ABNT. Use só cópias licenciadas e
não as distribua aos alunos. Na demonstração, o professor carrega a sua cópia. Cada aluno usa a
própria cópia, ou faz a prática só com a obra de referência.

## Como fazer em aula

1. No Claude, crie um **Projeto** chamado "Revisão de Laudo · Prática".
2. Em *Instruções*, cole o texto de `INSTRUCOES_DO_PROJETO.md`.
3. Em *Conhecimento do projeto*, envie as normas, a obra de referência e a planilha da amostra.
4. Abra uma conversa dentro do projeto, anexe o laudo fictício e cole o prompt de
   `PROMPT_analise_do_laudo.md`.
5. Compare a tabela de apontamentos com o gabarito dos erros plantados. Que erros o modelo achou?
   Quais ele perdeu? Quais ele inventou?

## Laudo fictício

O laudo de base será um laudo urbano por inferência estatística (NBR 14653-2) do Agnaldo,
anonimizado, com erros plantados e um gabarito. Ele ainda está pendente: o Agnaldo vai colocar o
laudo de base na pasta do curso.
