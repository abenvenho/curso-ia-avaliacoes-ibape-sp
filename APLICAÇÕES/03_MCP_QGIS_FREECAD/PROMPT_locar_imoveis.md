# Prompts · localizar os imóveis no QGIS

Use com a planilha `amostras_terrenos.csv` (pasta `CLAUDE - QGIS`), ou com qualquer amostra que
tenha latitude e longitude.

## Prompt 1 · localizar a amostra

```
No QGIS:
1. Carregue a planilha amostras_terrenos.csv como camada de pontos, usando as colunas lon e lat
   (sistema WGS 84, EPSG:4326).
2. Adicione o OpenStreetMap como mapa de fundo.
3. Rotule cada ponto com o código do dado (id) e o valor unitário (rs_m2), em R$/m².
4. Classifique os pontos em 5 faixas de valor unitário, da cor mais clara para a mais escura.
5. Dê zoom para mostrar todos os pontos.
Antes de cada etapa, diga o que vai fazer.
```

## Prompt 2 · relacionar a amostra ao avaliando

```
Crie um ponto para o imóvel avaliando nas coordenadas lat -23.4900, lon -46.7800, numa camada
chamada "Avaliando". Calcule a distância, em metros, de cada dado da amostra até o avaliando,
grave essa distância numa nova coluna e me mostre a tabela ordenada da mais próxima para a mais
distante. Desenhe um raio de 2 km em torno do avaliando.
```

## Prompt 3 · prancha para o laudo

```
Monte um layout A4 paisagem com o mapa, a legenda das faixas de valor, a escala gráfica, o norte,
o título "Localização dos dados de mercado" e a fonte "Pesquisa de mercado, 2026". Exporte em PDF
e diga onde o arquivo foi salvo.
```

## Para discutir com a turma

- O que a IA passou a "enxergar" com a conexão? E o que ela continua sem saber?
- Confira uma distância na mão, com a régua do QGIS.
- Que dados você **não** carregaria num projeto conectado à IA?
