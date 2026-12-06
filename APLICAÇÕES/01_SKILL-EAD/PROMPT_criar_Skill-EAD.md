# Prática 1 · Skill-EAD (Análise Exploratória de Dados)

**Habilidade 7 (analisar dados com critério), no bloco 4 do curso.**
Nesta prática não entregamos a skill pronta. Ela é criada ao vivo, com os alunos, a partir do prompt abaixo.

## Como fazer em aula

1. No Claude (app ou site), confira se as **Skills** estão ativadas em *Configurações › Capacidades*.
2. Abra uma conversa nova e cole o **Prompt A**. O Claude escreve a skill (SKILL.md e os scripts) e oferece salvá-la.
3. Revise o texto da skill com a turma antes de salvar. Leiam a descrição, o procedimento e as regras.
4. Teste em uma conversa nova com o **Prompt B** e uma planilha de amostra (por exemplo, um recorte das guias de ITBI que está em `AVM EXEMPLO/DADOS`).
5. Confira um resultado na mão, como a média, a mediana ou o λ de Box-Cox de uma variável, e ajuste a skill se precisar.

---

## Prompt A · criar a skill

```
Crie uma skill chamada Skill-EAD (nome técnico: skill-ead) para Análise Exploratória de Dados
de amostras de mercado usadas na avaliação de imóveis (ABNT NBR 14653-2).

OBJETIVO
Analisar as variáveis que afetam o valor do imóvel antes da modelagem, e mostrar ao avaliador
o comportamento de cada uma.

ENTRADA
Uma planilha Excel (.xlsx), com uma linha por dado de mercado. A variável dependente é o valor
unitário (Vu, em R$/m²). As independentes podem ser área construída, padrão, localização, estado
de conservação e outras. Se os nomes das colunas ou o tipo de cada variável (quantitativa,
qualitativa, dicotômica) não estiverem claros, pergunte antes de calcular.

PROCEDIMENTO
1. Conferência: número de dados, colunas, tipos, células vazias e duplicatas. Liste os problemas
   sem apagar nada.
2. Estatísticas descritivas de cada variável: n, média, mediana, desvio-padrão, coeficiente de
   variação, mínimo, máximo e quartis.
3. Gráficos de dispersão de Vu contra cada variável independente (Vu × área, Vu × padrão,
   Vu × localização, Vu × conservação…).
4. Box-plot de Vu e de cada variável quantitativa; box-plot de Vu por categoria nas qualitativas.
5. Pontos atípicos: aponte pelos critérios do box-plot (1,5 × amplitude interquartil) e pelo
   desvio padronizado (|z| > 2). Não exclua: liste cada um com a justificativa.
6. Normalidade: teste de Shapiro-Wilk (e Kolmogorov-Smirnov ou Anderson-Darling) e gráfico Q-Q
   de Vu e das variáveis quantitativas, ao nível de 5%.
7. Transformação de Box-Cox: estime o λ de Vu e das variáveis quantitativas positivas, indique a
   transformação usual mais próxima (1/x, ln x, √x, x, x²) e repita os testes de normalidade.
8. Correlações: matrizes de Pearson e de Spearman entre todas as variáveis, nas escalas original
   e transformada. Destaque |r| > 0,80 entre independentes, que indica risco de
   multicolinearidade.
9. Síntese: para cada variável, o sentido esperado da influência sobre o Vu e se os dados o
   confirmam, com as observações para o avaliador.

SAÍDA
No chat: um resumo com tabelas e gráficos. Se o usuário pedir relatório, gere um arquivo Word
(ou HTML) com todas as tabelas, gráficos e a síntese, e registre no fim os testes, o nível de
significância e as bibliotecas usadas.

REGRAS
- Faça todos os cálculos executando código; nunca estime de cabeça.
- Não invente dados nem complete células vazias.
- Não conclua sobre o valor do imóvel; as decisões de saneamento são do avaliador.
```

## Prompt B · usar a skill

```
Use a Skill-EAD na planilha anexa. A variável dependente é Vu (R$/m²).
Depois de me mostrar o resumo no chat, gere o relatório em Word.
```
