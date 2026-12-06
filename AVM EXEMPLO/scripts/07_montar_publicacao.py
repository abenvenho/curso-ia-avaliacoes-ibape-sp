"""
ETAPA 7 — Pasta do repositório PÚBLICO do app (`publicacao/`).

Copia SÓ o que o app publicado precisa, sem o histórico do projeto:
  app/, avm/, implantacao/ (pacote do script 06, sem SQL e sem unidade),
  relatorios/ (tabelas agregadas e figuras), .streamlit/config.toml,
  um README próprio e um .gitignore.
Ficam de fora: DADOS/, cache/, modelos_treinados/ (originais), notebooks/
(mostram linhas dos dados com SQL e unidade), CLAUDE.md, scripts e atalhos.

[DECISÃO DO USUÁRIO, 19/11/2026] Repositório público só com o app.

`publicacao/` é um repositório git próprio (ignorado pelo projeto principal).
Para atualizar o app publicado: rode 06 e 07 e depois, dentro de publicacao/,
`git add -A`, `git commit` e `git push`.

Como rodar (depois da etapa 06):
    ~/.venvs/avm-ibape/bin/python scripts/07_montar_publicacao.py
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from avm import config

DESTINO = config.RAIZ / "publicacao"
ENDERECO_APP = "https://avm-didatico-ibape.streamlit.app"   # Streamlit Community Cloud
PASTAS = ["app", "avm", "implantacao", "relatorios", ".streamlit"]
IGNORAR = shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store", "catboost_info")

README = f"""# AVM didático — ITBI São Paulo

[![Abrir no Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)]({ENDERECO_APP})

**Abrir o app:** {ENDERECO_APP}

Se o app estiver "dormindo" (após 12 h sem acesso), clique no botão para acordá-lo e aguarde cerca
de um minuto.

App didático de **avaliação automatizada de imóveis** (AVM) usado no curso do IBAPE-SP de
Inteligência Artificial aplicada à Engenharia de Avaliações. Mostra, passo a passo, como um AVM é
construído e testado fora da amostra: regressão linear (NBR 14653-2), CatBoost e SAR combinados num
ensemble, intervalos de predição conformais, explicação das estimativas (SHAP), avaliação por
comparáveis, mapas de valor e camadas urbanísticas do GeoSampa.

**Aviso.** Material didático. As estimativas **não** substituem um laudo de avaliação.

## Dados

- Guias de ITBI pagas em 2025 e 2026 (Prefeitura de São Paulo), cruzadas com o cadastro do IPTU.
  Nesta versão publicada as vendas **não** trazem o SQL nem o número da unidade.
- O valor declarado na guia não é necessariamente o valor de mercado.
- A área é a área construída do IPTU; para apartamentos inclui a área comum.
- Camadas urbanísticas: GeoSampa (Prefeitura de São Paulo).

## Estrutura

- `app/` — o app Streamlit (entrada: `app/app.py`; bibliotecas em `app/requirements.txt`)
- `avm/` — o pacote Python com os modelos, a validação e as ferramentas espaciais
- `implantacao/` — modelos treinados, dados enxutos, mapas e camadas (gerados fora deste repositório)
- `relatorios/` — relatórios de dados, modelos, validação e GeoSampa

## Rodar localmente

```bash
pip install -r app/requirements.txt
streamlit run app/app.py
```
"""

GITIGNORE = """__pycache__/
*.pyc
.DS_Store
catboost_info/
"""


def main():
    if not (config.RAIZ / "implantacao" / "cache").exists():
        sys.exit("Rode antes o script 06 (pacote implantacao/).")
    DESTINO.mkdir(exist_ok=True)
    # apaga o conteúdo anterior, preservando o .git da pasta pública
    for item in DESTINO.iterdir():
        if item.name == ".git":
            continue
        shutil.rmtree(item) if item.is_dir() else item.unlink()
    for pasta in PASTAS:
        shutil.copytree(config.RAIZ / pasta, DESTINO / pasta, ignore=IGNORAR)
    (DESTINO / "README.md").write_text(README, encoding="utf-8")
    (DESTINO / ".gitignore").write_text(GITIGNORE, encoding="utf-8")
    total = sum(p.stat().st_size for p in DESTINO.rglob("*") if p.is_file() and ".git" not in p.parts)
    print(f"Pasta pública montada em {DESTINO.relative_to(config.RAIZ)}/ ({total / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
