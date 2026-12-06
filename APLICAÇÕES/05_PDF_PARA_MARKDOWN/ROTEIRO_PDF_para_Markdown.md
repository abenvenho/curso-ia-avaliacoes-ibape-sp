# Demonstração · Do PDF ao Markdown (slide 63)

**Objetivo:** mostrar que o mesmo laudo custa muito menos tokens em Markdown do que em PDF, e que a
conversão pode ser feita sem terminal e sem código.

## Arquivos

- `Laudo_Ficticio_Gleba_Rural.pdf`: laudo rural fictício (15 páginas, 2 figuras), adaptado de um laudo
  real e descaracterizado (proprietário, autor, empresa, município, rodovias, matrícula, elementos,
  informantes, telefones e imagens). Dado verde: pode ir para qualquer IA.
- `Laudo_Ficticio_Gleba_Rural.docx`: versão editável.
- `Laudo_Ficticio_Gleba_Rural_referencia_MarkItDown.md`: conversão de referência, feita com o
  MarkItDown (biblioteca de linha de comando). Serve só para o professor comparar.

## Aplicativo sugerido (sem terminal)

**MinerU Desktop**, gratuito para Windows, macOS e Linux (https://mineru.net/client).
Arrastar o PDF, converter, exportar Markdown. Reconhece tabelas e faz OCR de PDF escaneado. Instale e teste antes da aula.

Alternativa no navegador, sem instalar nada: o *Space* **Docling – document to markdown**, da
Mozilla.ai, no Hugging Face (https://huggingface.co/spaces/mozilla-ai/document-to-markdown).
Enviar o PDF, clicar em converter para Markdown e baixar o `doc.md`.

Por que não o MarkItDown em aula: ele é ótimo, mas roda no terminal. E no PDF ele devolve
basicamente o texto corrido, sem títulos nem tabelas montadas. O MinerU e o Docling reconstroem a
estrutura.

## Passo a passo em aula

1. Abrir o MinerU Desktop (ou o Space do Docling) e arrastar `Laudo_Ficticio_Gleba_Rural.pdf`.
2. Converter e exportar o `.md`.
3. Abrir o `.md` (no Bloco de Notas, no TextEdit ou no próprio Claude) e conferir:
   títulos com `#`, a tabela de estatísticas (4.4), a tabela do CAPM (4.5), as figuras (viram
   apenas uma referência) e os números do valor final.
4. Contar os tokens do `.md` no **Tokenizer** da OpenAI (https://platform.openai.com/tokenizer):
   colar o texto e ler o total. É visual, direto no navegador.
5. Comparar com a contagem do PDF (tabela abaixo).

## Contagem de tokens (feita na preparação)

| Formato | Tokens | Como foi contado |
|---|---:|---|
| PDF, apenas o texto extraído | 5.437 | tokenizador o200k (GPT-4o), sobre o texto do PDF |
| Markdown (MarkItDown) | 5.587 | tokenizador o200k (GPT-4o) |
| PDF enviado ao Claude | ≈ 29.500 (estimativa) | texto (≈ 5.500) + uma imagem por página (até ≈ 1.600 tokens × 15 páginas) |

Leitura para a turma:

- Quando o Claude recebe um PDF, ele lê o texto **e** uma imagem de cada página. É isso que
  multiplica o custo: o mesmo laudo passa de cerca de 5,5 mil para cerca de 30 mil tokens.
- Em texto puro, PDF e Markdown custam quase o mesmo. A vantagem do Markdown está em tirar a imagem
  das páginas e manter a estrutura (títulos, tabelas) com poucos símbolos.
- Menos tokens significa mais documentos na janela de contexto, menor custo e menos esquecimento
  (slide 44).
- A contagem exata depende do tokenizador de cada modelo. O Claude não publica o dele, por isso
  o número do Claude é uma estimativa. Refaça a conta do `.md` gerado em aula com o aplicativo
  escolhido.

## Cuidado

- Conferir números e tabelas depois da conversão: OCR e reconstrução de tabelas também erram.
- Figuras não viram texto. Se uma informação só existe na imagem (um croqui, uma planta), ela se
  perde no Markdown.
- Semáforo: aplicativos na nuvem (Space do Hugging Face, versão online do MinerU) só com dado verde.
  Para documento sigiloso, use o aplicativo local.
