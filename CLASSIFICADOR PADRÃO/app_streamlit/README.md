# Classificador didático de padrão construtivo — app Streamlit

> **VÁLIDO SOMENTE PARA FINS DIDÁTICOS.** Demonstração do uso de IA no enquadramento de padrão construtivo.
> Não substitui vistoria nem o enquadramento por engenheiro ou arquiteto habilitado.
> Ferramenta independente; não é publicação do IBAPE/SP.

Base técnica: IBAPE/SP — *Valores de Edificações de Imóveis Urbanos – Unidades Isoladas* (VEIU 2019) e *Índice de Unidades Padronizadas* (IUP 2019).

O app recebe **fotos, descrição textual ou ambos**, identifica a tipologia (Barraco, Casa, Galpão, Cobertura, Apartamento, Escritório), pede a um modelo de IA que leia cada atributo da rubrica e calcula o padrão por **votação ponderada**. Em seguida, um **auditor** tenta refutar o resultado. É o mesmo método da versão HTML do curso: os mesmos prompts e a mesma pontuação, conferidos caso a caso.

---

## 1. Instalar e abrir (uma vez por computador)

Pré-requisito: **Python 3.9 ou mais recente** (<https://www.python.org/downloads/>). No Windows, marque **"Add Python to PATH"** na instalação.

### Windows
Dê dois cliques em **`iniciar_windows.bat`**. Na primeira vez ele cria um ambiente isolado (`.venv`) e instala as dependências (1 a 3 minutos). Depois, o app abre no navegador.

### macOS
Dê dois cliques em **`iniciar_mac.command`**. Se o macOS bloquear, abra o Terminal nesta pasta e rode:

```bash
bash iniciar_mac.command
```

### Manualmente (qualquer sistema)

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

O app abre em <http://localhost:8501>. Para encerrar, feche a janela do terminal (ou `Ctrl+C`).

---

## 2. Escolher o modelo de IA (barra lateral)

| Perfil | Precisa de | Observações |
|---|---|---|
| **Manual — copiar e colar** | Só a sua assinatura (ChatGPT, Claude, Gemini…) | O app mostra o prompt de cada etapa; você cola no chat, anexa as fotos e cola a resposta de volta. Funciona com qualquer chat. |
| **OpenAI, Anthropic, Gemini, OpenRouter** | Chave de API do provedor | Cobrança por uso, conforme a sua conta de API (que é separada da assinatura do chat). |
| **Ollama / LM Studio (local)** | O programa rodando no seu computador | Nada sai do computador. Use um modelo com visão para analisar fotos (ex.: `ollama pull gemma3`). Não precisa configurar CORS. |
| **Outro compatível com OpenAI** | URL do servidor (e chave, se houver) | vLLM, llama.cpp, Groq, DeepSeek, servidor da instituição etc. |
| **Jev — TypeSafe** (modelo de decisão) | Chave da TypeSafe (console.typesafe.ai) | Não gera texto: responde a perguntas fechadas com probabilidades. Modelo `jev-latest`. |
| **Clef — Cloudflare Workers AI** (modelo de decisão) | ID da conta Cloudflare + token com permissão de Workers AI | Modelos `clef` (mais preciso) ou `clef-flash` (mais rápido). Até 4 fotos por chamada. |
| **Outro modelo de decisão (API System One)** | URL do servidor | Ex.: Clef aberto servido pelo SGLang (`http://localhost:30000/v1`). |

Marque mais de um perfil para o app **comparar os modelos** no mesmo imóvel.

**Por que não dá para "logar" com a assinatura?** A Anthropic proíbe o uso da assinatura do Claude em aplicativos de terceiros. A OpenAI só libera o plano do ChatGPT em aplicativos de código aberto com login próprio ("Sign in with ChatGPT"), que este app ainda não implementa. Por isso existe o modo manual. Para o Claude automático na conta de quem usa, há a versão publicada no claude.ai (link no guia do app).

### Como funcionam os modelos de decisão
Cada atributo da rubrica vira uma pergunta em escala, com os descritores do estudo como níveis, mais uma pergunta "dá para avaliar este atributo?". O modelo devolve a probabilidade de cada nível. O app converte isso para o mesmo formato dos outros perfis, de modo que a votação ponderada, o índice, o Foc, os alertas e o relatório são idênticos: só a leitura dos atributos muda. O auditor é uma releitura independente entre os padrões vizinhos. As probabilidades são a confiança do modelo, não a probabilidade objetiva de o imóvel pertencer a um padrão.

### Chaves de API sem digitar toda vez (opcional)
Copie `.streamlit/secrets.toml.example` para `.streamlit/secrets.toml` e preencha as chaves que tiver. Os perfis desses provedores são criados automaticamente ao abrir o app, e embaixo do campo aparece o aviso "Usando a chave configurada neste computador". **Não compartilhe esse arquivo:** quem tiver o arquivo usa a sua conta.

Perfis (sem as chaves) podem ser salvos e carregados em **"Salvar ou carregar perfis"**, na barra lateral.

---

## 3. Usar

1. Aba **Classificar**: escolha a tipologia (ou "Detectar automaticamente"), envie fotos e legende cada uma ("Fachada", "Banheiro"…), escreva ou cole a descrição e, se quiser, preencha os dados complementares.
2. Clique em **Classificar**.
3. Em cada resultado você verá: padrão e variante, índice Pc sugerido dentro da faixa do estudo, confiança, votos por padrão, juízo global do modelo, auditor, alertas, evidências atributo por atributo, estado de conservação indicativo e Foc (se informar a idade aparente).
4. Baixe o **relatório (.txt ou HTML para imprimir/PDF)** ou os **dados (.json)**. Todo relatório sai com o aviso didático.

A aba **Rubrica** mostra exatamente o que o modelo recebe: faixas de Pc, Ir, R e a matriz de atributos com os pesos.

---

## 4. Publicar para a turma (opcional) — Streamlit Community Cloud

1. Crie um repositório no GitHub com o conteúdo desta pasta (o `.gitignore` já exclui `.venv` e `secrets.toml`).
2. Em <https://share.streamlit.io>, clique em **Create app**, escolha o repositório e o arquivo `app.py`.
3. Compartilhe o link com os alunos.

Na nuvem: o **modo manual** e os provedores por **chave de API** funcionam; **modelos locais não** (lá, `localhost` é o servidor da nuvem). As chaves digitadas passam pelo servidor que hospeda o app. Não coloque a sua chave nos *secrets* do app publicado, senão todos os alunos usarão (e gastarão) a sua conta.

---

## 5. Distribuir aos alunos sem levar a sua conta

O app e a página HTML não trazem chave nenhuma: cada aluno digita a própria (ou usa o modo manual, ou um modelo local). O risco é copiar a pasta inteira depois de criar o seu `secrets.toml`. Para evitar isso, gere o pacote com:

- **macOS:** dois cliques em `preparar_pacote_alunos.command`
- **Windows ou qualquer sistema:** `python preparar_pacote_alunos.py`

O script cria `PACOTE_ALUNOS/classificador_padrao_alunos.zip`, ao lado desta pasta, **sem** o `secrets.toml`, sem o ambiente `.venv` e sem perfis salvos, e procura em todos os arquivos qualquer coisa com cara de chave. Se encontrar, não gera o pacote e diz em qual arquivo está.

Em computador compartilhado (laboratório), oriente os alunos a não marcar "Lembrar a chave" na página HTML, ou a usar o botão **Esquecer chaves deste navegador** ao terminar.

---

## 6. Estrutura

```
app.py                         interface Streamlit
classificador/kb.json          rubrica (atributos, descritores, faixas de Pc, Ir, R, Quadro 1)
classificador/motor.py         prompts, chamadas aos modelos, leitura do JSON, pontuação, auditor, relatório
classificador/decisao.py       modelos de decisão (Jev, Clef): perguntas por etapa e conversão das probabilidades
testes/test_motor.py           testes automáticos do motor (pytest)
testes/test_decisao.py         testes dos modelos de decisão contra um servidor simulado
testes/servidor_decisao_simulado.py   imita as APIs do Jev e do Clef, sem chave e sem internet
preparar_pacote_alunos.py      gera o ZIP para os alunos, sem chaves
requirements.txt               dependências
iniciar_windows.bat / iniciar_mac.command
```

Para conferir o motor: `pip install pytest` e `pytest testes`.

## 7. Cuidados que o app sinaliza

- **Padrão ≠ conservação**: deterioração não rebaixa o padrão; vai para o estado de conservação e o Foc.
- **IUP no Método Evolutivo**: vedado (IUP, item 3.3.4).
- **Variantes com/sem elevador (IUP)**: as faixas se sobrepõem entre padrões vizinhos; o resultado é sempre padrão + variante.
- **Lacunas e faixas abertas (VEIU)**: Casa Luxo, Galpão Superior e Escritório Luxo não têm máximo publicado.
- **Inconsistência no IUP**: o máximo do Apartamento Simples sem elevador aparece como 3,837 na p. 17 e como 3,827 na Tabela 5 e no Quadro A6. O app usa 3,827.
- A posição dentro da faixa (terço inferior, centro, superior) é uma **heurística didática**, não um critério dos estudos.

---

**VÁLIDO SOMENTE PARA FINS DIDÁTICOS.**
