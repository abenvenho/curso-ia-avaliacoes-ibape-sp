# Prática 4 · Artefato de regressão linear (vibe coding)

**Habilidade 8 (construir com IA), no bloco 4 do curso.**
O aplicativo é construído ao vivo, por etapas. Não entregamos o programa pronto.

## Como fazer em aula

1. No Claude, cole o **Prompt A**. O Claude cria um *artefato*, um aplicativo que roda na própria
   janela.
2. Teste com os 30 dados fictícios que o próprio artefato gera, e depois com uma amostra da turma.
3. **Confira com uma referência independente**, como a função PROJ.LIN (LINEST) do Excel ou outro
   programa de regressão que você já use. Se os coeficientes não baterem, peça a correção.
4. Peça as melhorias com os prompts B, C e D, uma de cada vez, testando depois de cada uma.
5. Baixe o arquivo **.html**. Ele é o "executável": abre com dois cliques, sem internet e sem
   instalar nada.

> Se a turma quiser um executável de Windows (.exe), o caminho é outro: pedir a mesma ferramenta
> em Python a um assistente de código (Claude Code, por exemplo) e empacotá-la com PyInstaller.
> Fica como tarefa para depois do curso.

---

## Prompt A · o aplicativo

```
Crie um aplicativo em um único arquivo HTML (HTML + JavaScript, sem servidor, funcionando offline
no navegador) para regressão linear múltipla aplicada à avaliação de imóveis e de bens em geral,
segundo a ABNT NBR 14653-2 (imóveis urbanos) e a NBR 14653-3 (imóveis rurais).

ENTRADA
- O usuário carrega uma planilha (.xlsx ou .csv), escolhe a variável dependente e as
  independentes, e informa as características do bem avaliando.
- Inclua um botão "dados de exemplo" que gere 30 dados fictícios de terrenos urbanos.

FUNÇÕES
1. Transformações por variável: x, 1/x, ln(x), x², √x e 1/x². Inclua uma busca automática da
   combinação de melhor R² ajustado, com o aviso de que a escolha final é do avaliador.
2. Box-Cox: λ ótimo da variável dependente, com o gráfico do log da verossimilhança.
3. Modelo: coeficientes, erro-padrão, estatística t e significância de cada regressor; estatística
   F e significância do modelo; R, R² e R² ajustado; equação na escala original.
4. Hipóteses do modelo:
   - normalidade dos resíduos: histograma, gráfico Q-Q, teste de Shapiro-Wilk e percentual dos
     resíduos padronizados entre ±1, ±1,64 e ±1,96;
   - homocedasticidade: gráfico dos resíduos × valores ajustados e teste de Breusch-Pagan;
   - multicolinearidade: matriz de correlações e VIF de cada regressor;
   - autocorrelação: teste de Durbin-Watson, com o aviso de que só tem sentido com dados ordenados
     (por data ou por posição).
5. Gráficos: valores observados × previstos (com a reta de 45°) e resíduos padronizados × ajustados.
6. Pontos atípicos e influentes: resíduos padronizados acima de 2, distância de Cook e alavancagem.
   Permita excluir e reincluir um dado e recalcular, registrando cada decisão num histórico.
7. Avaliação do bem: valor pontual (estimativa central), intervalo de confiança de 80%, campo de
   arbítrio de ±15% em torno da estimativa central, grau de fundamentação (com a pontuação item a
   item da tabela da norma escolhida: parte 2 ou parte 3) e grau de precisão.
8. Relatório: botão para baixar um relatório em HTML (que possa ser impresso em PDF) com todas as
   tabelas, os gráficos e o histórico de decisões.

REGRAS
- Interface e comentários do código em português.
- Separe as abas: Dados · Transformações · Modelo · Hipóteses · Influentes · Avaliação · Relatório.
- Antes de entregar, teste com os dados de exemplo e me mostre os coeficientes, para que eu os
  confira numa calculadora independente.
```

## Prompt B · conferência

```
Os coeficientes que obtive no Excel (PROJ.LIN) foram: [colar aqui]. Compare com os do aplicativo.
Se houver diferença, encontre o erro no código, corrija e me explique a causa.
```

## Prompt C · ajuste à norma

```
Revise as tabelas de grau de fundamentação e de grau de precisão do aplicativo contra a
NBR 14653-2 que anexei. Liste cada item, a pontuação que o aplicativo atribui e o texto da norma.
Corrija o que estiver diferente.
```

## Prompt D · uso fora do Claude

```
Gere a versão final do arquivo HTML, com todas as bibliotecas embutidas no próprio arquivo, para
funcionar sem internet. Coloque no topo a versão, a data e o aviso: "Ferramenta didática.
Os resultados devem ser conferidos pelo avaliador responsável."
```
