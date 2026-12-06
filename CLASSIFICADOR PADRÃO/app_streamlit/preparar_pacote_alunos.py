"""
Gera o pacote do classificador para os alunos SEM nenhuma chave de API ou conta do professor.

Inclui: esta pasta (app Streamlit) e a página classificador_padrao_VEIU_IUP.html, se estiver na pasta de cima.
Exclui: .streamlit/secrets.toml, .venv, __pycache__, perfis salvos (*.json fora de classificador/), arquivos ocultos do sistema.
Antes de gravar, procura textos com cara de chave; se achar, para e mostra onde.

Uso:  python preparar_pacote_alunos.py        (no macOS: dois cliques em preparar_pacote_alunos.command)
VÁLIDO SOMENTE PARA FINS DIDÁTICOS.
"""
from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
HTML = RAIZ / "classificador_padrao_VEIU_IUP.html"
DESTINO = RAIZ / "PACOTE_ALUNOS" / "classificador_padrao_alunos.zip"

EXCLUIR_PASTAS = {".venv", "venv", "__pycache__", ".pytest_cache", ".git", ".idea", ".vscode"}
EXCLUIR_ARQUIVOS = {"secrets.toml", ".DS_Store", "Thumbs.db", ".env"}

# padrões típicos de chaves (OpenAI, Anthropic, Google, OpenRouter, GitHub, tokens longos atribuídos a variáveis de chave)
PADROES = [
    re.compile(r"sk-(?:ant-|or-|proj-)?[A-Za-z0-9_-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{30,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}"),
    re.compile(r"(?i)(?:api[_-]?key|token|chave|secret|account[_-]?id)\s*[=:]\s*[\"']([A-Za-z0-9_\-]{24,})[\"']"),
]


def arquivos() -> list[Path]:
    out = []
    for p in sorted(AQUI.rglob("*")):
        rel = p.relative_to(AQUI)
        if any(parte in EXCLUIR_PASTAS for parte in rel.parts) or not p.is_file():
            continue
        if p.name in EXCLUIR_ARQUIVOS or p.suffix in (".pyc", ".zip"):
            continue
        if p.suffix == ".json" and rel.parts[0] != "classificador":   # perfis baixados pelo app
            continue
        out.append(p)
    return out


def suspeitas(p: Path) -> list[str]:
    try:
        texto = p.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        return []
    achados = []
    for n, linha in enumerate(texto.splitlines(), 1):
        for rx in PADROES:
            m = rx.search(linha)
            if m:
                achados.append(f"{p.name}, linha {n}: …{m.group(0)[:12]}…")
    return achados


def main() -> int:
    lista = arquivos()
    if HTML.exists():
        lista.append(HTML)
    problemas = [a for p in lista for a in suspeitas(p)]
    if problemas:
        print("NÃO gerei o pacote: há texto com cara de chave de API nestes arquivos:")
        for a in problemas:
            print("  -", a)
        print("Apague a chave do arquivo (ou confira se é um falso alarme) e rode de novo.")
        return 1
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(DESTINO, "w", zipfile.ZIP_DEFLATED) as z:
        for p in lista:
            nome = p.name if p == HTML else str(Path("app_streamlit") / p.relative_to(AQUI))
            z.write(p, nome)
    print(f"Pacote gerado: {DESTINO}")
    print(f"{len(lista)} arquivos; sem secrets.toml, sem .venv e sem perfis salvos. Nenhum texto com cara de chave encontrado.")
    return 0


if __name__ == "__main__":
    code = main()
    if sys.stdin.isatty() and sys.platform == "darwin":
        input("Pressione Enter para fechar.")
    sys.exit(code)
