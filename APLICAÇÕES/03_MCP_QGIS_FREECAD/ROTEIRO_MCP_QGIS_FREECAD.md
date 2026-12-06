# Prática 3 · Conectar o Claude ao QGIS (e ao FreeCAD) por MCP

**Habilidade 6 (conectar a IA a aplicativos), no bloco 3 do curso.**

## A ideia em uma frase

O **MCP (Model Context Protocol)** é um padrão de "tomada": um pequeno programa (o *servidor MCP*)
fica entre o Claude e um aplicativo e oferece a ele ferramentas, como "carregar camada", "criar
ponto" ou "exportar mapa". O Claude decide quando usar cada ferramenta, e você aprova as ações.

```
Claude Desktop  ⇄  servidor MCP (programa local)  ⇄  plugin no QGIS / FreeCAD
  (o pedido)           (traduz o pedido)              (executa no aplicativo)
```

> Os repositórios citados abaixo são projetos de código aberto da comunidade e mudam com o tempo.
> **Confira o README de cada um uma semana antes da aula** e ensaie a instalação num computador limpo.

---

## Parte A · QGIS (localizar os imóveis da amostra)

### O que instalar (uma vez)

| # | Item | Onde |
|---|------|------|
| 1 | **QGIS** (versão LTR) | qgis.org |
| 2 | **Claude Desktop** (o app, não o site) | claude.ai/download |
| 3 | **uv**, o gerenciador de Python | Mac: `curl -LsSf https://astral.sh/uv/install.sh \| sh` · Windows (PowerShell): `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 \| iex"` |
| 4 | O projeto **qgis_mcp** (GitHub: `jjsantos01/qgis_mcp`) | botão *Code › Download ZIP*, descompactar numa pasta fixa |

### Passo a passo

1. **Plugin no QGIS.** Copie a pasta `qgis_mcp_plugin` do projeto baixado para a pasta de plugins do QGIS:
   - Mac: `~/Library/Application Support/QGIS/QGIS3/profiles/default/python/plugins/`
   - Windows: `%APPDATA%\QGIS\QGIS3\profiles\default\python\plugins\`
2. Abra o QGIS, vá em *Complementos › Gerenciar e instalar complementos › Instalados* e ative **QGIS MCP**.
3. No menu do plugin, abra o painel do QGIS MCP e clique em **Start Server**. O plugin passa a
   escutar na porta local 9876.
4. **Configurar o Claude Desktop.** Em *Configurações › Desenvolvedor › Editar configuração*, abra o
   arquivo `claude_desktop_config.json` e inclua:

```json
{
  "mcpServers": {
    "qgis": {
      "command": "uv",
      "args": ["--directory", "/CAMINHO/ATE/qgis_mcp/src/qgis_mcp", "run", "qgis_mcp_server.py"]
    }
  }
}
```

   Troque `/CAMINHO/ATE` pela pasta onde você descompactou o projeto. No Windows, use barras
   duplas: `C:\\Users\\voce\\qgis_mcp\\src\\qgis_mcp`.
5. **Feche o Claude Desktop por completo e abra de novo.** As ferramentas do QGIS aparecem no menu de
   ferramentas da caixa de mensagem.
6. **Teste de conexão:** "Verifique a conexão com o QGIS e liste as camadas do projeto aberto."

### Problemas comuns

| Sintoma | Causa provável |
|---|---|
| As ferramentas não aparecem | Erro de vírgula ou chave no JSON, ou o Claude Desktop não foi reiniciado por completo |
| "Connection refused" | O botão *Start Server* não foi clicado no QGIS, ou o QGIS foi fechado |
| `uv` não encontrado | Feche e reabra o terminal ou o computador depois de instalar o `uv`, ou use o caminho completo do `uv` no JSON |

### Cuidados (semáforo de dados)

- O servidor MCP **executa ações no seu computador**. Leia cada pedido de permissão antes de aprovar.
- Em aula, use só **camadas públicas** e a amostra fictícia ou pública.
- Não conecte pastas com dados de clientes à IA sem saber o que ela passa a enxergar.

---

## Parte B · FreeCAD (alternativa)

1. Instale o **FreeCAD** (freecad.org) e o **uv** (como acima).
2. Baixe o projeto **freecad-mcp** (GitHub: `neka-nat/freecad-mcp`) e copie a pasta `addon/FreeCADMCP` para:
   - Mac: `~/Library/Application Support/FreeCAD/Mod/`
   - Windows: `%APPDATA%\FreeCAD\Mod\`
3. Abra o FreeCAD, selecione a bancada **MCP Addon** e clique em **Start RPC Server**.
4. No `claude_desktop_config.json`, inclua dentro de `mcpServers`:

```json
"freecad": { "command": "uvx", "args": ["freecad-mcp"] }
```

5. Reinicie o Claude Desktop e teste: "Crie no FreeCAD um lote retangular de 12 × 30 m e uma
   edificação de 8 × 15 m com recuo frontal de 4 m. Informe a taxa de ocupação."

---

## Prompts da prática

Veja `PROMPT_locar_imoveis.md`.
