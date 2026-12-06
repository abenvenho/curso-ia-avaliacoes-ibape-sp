# Prática · Coleta de dados de mercado em portais (slide 73)

**Habilidade 7 (analisar dados com critério), bloco 4, logo antes da Skill-EAD.**
A coleta devolve uma planilha Excel que é a entrada da Skill-EAD (slide 74): uma linha por anúncio,
com o valor unitário (Vu, em R$/m²) como variável dependente.

## Recorte

- **Região:** Av. Higienópolis, Av. Angélica, Rua da Consolação e entornos (Higienópolis,
  Consolação, Santa Cecília, Vila Buarque e Pacaembu, junto a esses eixos), São Paulo/SP.
- **Tipo:** imóveis comerciais à venda: salas e conjuntos comerciais, lojas de rua e de galeria.
- **Meta:** de 30 a 50 anúncios.

## Como fazer em aula

1. No Claude, ative a **pesquisa na web**. Se a turma tiver o **Claude in Chrome**, use-o: ele navega
   nos portais à vista de todos, e os portais costumam bloquear a leitura automática por pesquisa.
2. Cole o prompt abaixo e acompanhe a coleta. Interrompa se ele começar a inventar ou a repetir anúncios.
3. Baixe a planilha e confira 3 linhas abrindo o link do anúncio.
4. Leve a planilha para a Skill-EAD (Prompt B da prática 1).

Respeite os termos de uso dos portais: a coleta é manual e assistida, em pequena quantidade, para
fins didáticos. Anúncio publicado é dado verde, mas **não colete nome, telefone ou e-mail de
anunciantes**.

## Prompt

```
Você é engenheiro de avaliações e vai montar uma amostra de mercado conforme a ABNT NBR 14653-2.

TAREFA
Pesquise em portais imobiliários (por exemplo ZAP Imóveis, Viva Real, Imovelweb, QuintoAndar e
sites de imobiliárias) imóveis COMERCIAIS À VENDA na região da Av. Higienópolis, Av. Angélica e
Rua da Consolação e entornos, em São Paulo/SP: salas e conjuntos comerciais e lojas.
Reúna de 30 a 50 anúncios diferentes.

REGRAS
1. Registre só o que está escrito no anúncio. Campo ausente fica "não informado"; nunca zero
   e nunca estimado.
2. Cada linha precisa do link do anúncio e da data da coleta.
3. O mesmo imóvel anunciado em portais diferentes (mesmo endereço, área e preço parecidos):
   mantenha as linhas, marque como "duplicata provável" e indique a linha de referência.
   Não apague nada.
4. Não colete nome, telefone ou e-mail de anunciantes.
5. Se o portal bloquear o acesso, diga qual e siga para o próximo; não invente anúncios.
6. Calcule o Vu executando código, e não de cabeça.

PLANILHA (Excel, .xlsx), aba "Dados", uma linha por anúncio, nesta ordem:
id | portal | link | data_coleta | tipo (sala, conjunto, loja) | endereco (logradouro e número,
se houver) | bairro | eixo (Higienópolis, Angélica, Consolação ou entorno) | area_util_m2 |
area_total_m2 | preco_R$ | Vu (preço ÷ área útil, R$/m²) | vagas | andar | idade_ou_ano |
padrao (alto, médio, normal; só se o anúncio permitir julgar) | conservacao (novo, bom,
regular, a reformar) | condominio_R$_mes | iptu_R$_ano | distancia_metro_m (só se o anúncio
informar) | situacao (ok, duplicata provável, dado incompleto) | observacoes

Aba "Dicionário": o significado e a unidade de cada coluna, e o tipo de variável (quantitativa,
qualitativa ou dicotômica), para a Skill-EAD.
Aba "Decisões": cada decisão tomada na coleta (o que entrou, o que ficou de fora e por quê).

NO CHAT
Mostre um resumo: anúncios por portal e por tipo, faixas de área e de Vu, quantos campos
"não informado" por coluna e as duplicatas prováveis. Não conclua sobre valor de mercado.
```

## Ligação com a Skill-EAD

Ao usar a Skill-EAD com esta planilha, diga qual é a variável dependente e quais colunas são
independentes, por exemplo:

```
Use a Skill-EAD na planilha anexa (aba "Dados"). A variável dependente é Vu (R$/m²).
Independentes: area_util_m2, vagas, andar, idade_ou_ano, padrao, conservacao, eixo e tipo.
Ignore as linhas marcadas como "duplicata provável". Gere o relatório em Word.
```
