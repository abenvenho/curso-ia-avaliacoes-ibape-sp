"""
ETAPA 1 — Preparar os dados.

    Lê os CSVs de ITBI (treino 2025 e teste 2026), aplica o saneamento,
    cria as variáveis, estima o índice temporal de preços e grava:
      cache/dados_treino.parquet, cache/dados_teste.parquet
      relatorios/dados.md, relatorios/saneamento.csv, relatorios/indice_temporal.csv
      relatorios/figuras/indice_temporal.png

Como rodar (na pasta do projeto):
    ~/.venvs/avm-ibape/bin/python scripts/01_preparar_dados.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.neighbors import NearestNeighbors

from avm import config, dados
from avm.relatorio import tabela_md

FIGURAS = config.PASTA_RELATORIOS / "figuras"


def investigar_spatial_block(df):
    """Confere como os 10 'spatial_block' do hackathon foram definidos."""
    centroides = df.groupby("spatial_block")[["x_utm", "y_utm"]].mean()
    xy = df[["x_utm", "y_utm"]].to_numpy()
    dist2 = ((xy[:, None, :] - centroides.to_numpy()[None]) ** 2).sum(-1)
    mais_proximo = centroides.index.to_numpy()[dist2.argmin(1)]
    return {
        "pct_no_centroide_mais_proximo": 100 * (mais_proximo == df["spatial_block"]).mean(),
        "quadras_divididas": int((df.groupby("sector_block_key").spatial_block.nunique() > 1).sum()),
        "edificios_divididos": int((df.groupby("building_group").spatial_block.nunique() > 1).sum()),
        "vendas_por_bloco": df["spatial_block"].value_counts().sort_index().to_dict(),
    }


def concentracao_por_edificio(df):
    """Quanto das vendas está em prédios com muitas vendas, e a que distância
    ficam os 10 vizinhos mais próximos (o problema do 'mesmo prédio')."""
    n_por_predio = df.groupby("building_group")["y"].transform("size")
    ap = df[df.property_type == "apartment"]
    nn = NearestNeighbors(n_neighbors=11).fit(ap[["x_utm", "y_utm"]])
    dist, _ = nn.kneighbors(ap[["x_utm", "y_utm"]])
    return {
        "pct_vendas_predio_5mais": 100 * (n_por_predio >= 5).mean(),
        "pct_aptos_10_vizinhos_distancia_zero": 100 * (dist[:, 1:].max(1) == 0).mean(),
    }


def grafico_indice(indices):
    FIGURAS.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    cores = {"apartment": "#1f77b4", "house": "#2ca02c", "commercial": "#d62728"}
    for tip, tab in indices.items():
        ax.plot(tab["month_index"], tab["indice"], "o-", color=cores[tip],
                label=f"{config.NOME_TIPOLOGIA[tip]} (dummies de mês)")
        ax.plot(tab["month_index"], tab["indice_tendencia"], "--", color=cores[tip],
                alpha=0.7, label=f"{config.NOME_TIPOLOGIA[tip]} (tendência linear)")
    ax.axhline(100, color="grey", lw=0.8)
    meses = indices["apartment"]["month_index"]
    ax.set_xticks(meses, [dados.rotulo_mes(m) for m in meses], rotation=45, ha="right")
    ax.set_ylabel("Índice (dez/2025 = 100)")
    ax.set_title("Índice hedônico de preços por tipologia — ITBI São Paulo")
    ax.legend(fontsize=8, ncol=2)
    fig.tight_layout()
    fig.savefig(FIGURAS / "indice_temporal.png", dpi=130)
    plt.close(fig)


def resumo_descritivo(df):
    linhas = []
    for tip in config.TIPOLOGIAS:
        g = df[df.property_type == tip]
        vu = g["declared_price_brl"] / g["reference_area_m2"]
        linhas.append({
            "tipologia": config.NOME_TIPOLOGIA[tip], "n": len(g),
            "R$/m² mediana": vu.median(), "R$/m² p5": vu.quantile(.05),
            "R$/m² p95": vu.quantile(.95), "área mediana (m²)": g["reference_area_m2"].median(),
            "idade mediana": g["age_years"].median(), "preço mediano (R$)": g["declared_price_brl"].median(),
            "% financiado": 100 * g["is_financed"].mean(),
            "preço/VVR mediana": g["price_to_assessed_ratio"].median(),
        })
    return pd.DataFrame(linhas)


def main():
    config.PASTA_CACHE.mkdir(exist_ok=True)
    config.PASTA_RELATORIOS.mkdir(exist_ok=True)

    print("Lendo CSVs...")
    bruto_treino = dados.ler_csv(config.ARQUIVO_TREINO)
    bruto_teste = dados.ler_csv(config.ARQUIVO_TESTE)

    print("Saneamento (limites de R$/m² calculados no treino)...")
    treino, cont_treino, limites = dados.sanear(bruto_treino, config.DATA_TRANSACAO_MAXIMA_TREINO)
    teste, cont_teste, _ = dados.sanear(bruto_teste, "2026-12-31", limites)

    # As variáveis são criadas juntas (treino + teste) só para que o esquema
    # de numeração dos prédios (extração do andar) use todos os endereços.
    # Nenhuma informação de PREÇO do teste é usada aqui.
    print("Criando variáveis (inclui extração do andar)...")
    juntos = pd.concat([treino.assign(origem="treino"), teste.assign(origem="teste")],
                       ignore_index=True)
    juntos = dados.criar_variaveis(juntos)
    treino = juntos[juntos.origem == "treino"].reset_index(drop=True)
    teste = juntos[juntos.origem == "teste"].reset_index(drop=True)

    # Conferência da extração do andar contra o andar escrito por extenso
    ap = juntos[juntos.property_type == "apartment"]
    explicitos = ap[ap.andar_metodo == "explicito"]
    pelo_numero = dados.andar_pelo_numero(explicitos)
    conferivel = pelo_numero.notna()
    acerto_andar = 100 * (pelo_numero[conferivel] == explicitos.loc[conferivel, "andar"]).mean()

    print("Índice temporal hedônico...")
    indices, tendencias = {}, {}
    for tip in config.TIPOLOGIAS:
        indices[tip], tendencias[tip] = dados.indice_temporal_mensal(treino, tip)
    grafico_indice(indices)
    tabela_indices = pd.concat([t.assign(tipologia=tip) for tip, t in indices.items()])
    tabela_indices.to_csv(config.PASTA_RELATORIOS / "indice_temporal.csv", index=False)

    sb = investigar_spatial_block(bruto_treino)
    conc = concentracao_por_edificio(treino)

    treino.to_parquet(config.PASTA_CACHE / "dados_treino.parquet")
    teste.to_parquet(config.PASTA_CACHE / "dados_teste.parquet")
    pd.concat([cont_treino.assign(arquivo="treino 2025"),
               cont_teste.assign(arquivo="teste 2026")]).to_csv(
        config.PASTA_RELATORIOS / "saneamento.csv", index=False)

    # ------------------------------------------------------------------
    # Relatório
    # ------------------------------------------------------------------
    met = ap["andar_metodo"].value_counts()
    tab_andar = pd.DataFrame({"método": met.index, "vendas": met.values,
                              "%": 100 * met.values / met.sum()})
    tab_tend = pd.DataFrame([{"tipologia": config.NOME_TIPOLOGIA[t],
                              "taxa mensal (ln)": v["taxa_mensal"],
                              "erro-padrão": v["erro_padrao_taxa"],
                              "variação anual (%)": v["taxa_anual_pct"]}
                             for t, v in tendencias.items()])
    lim_txt = "; ".join(f"{config.NOME_TIPOLOGIA[t]}: R$ {np.exp(a):,.0f} a R$ {np.exp(b):,.0f}/m²"
                        for t, (a, b) in limites.items())
    vu_bruto = bruto_treino.declared_price_brl / bruto_treino.reference_area_m2
    texto = f"""# Etapa 1 — Dados: saneamento, variáveis e índice temporal

Gerado por `scripts/01_preparar_dados.py`. Semente = {config.SEED}.

## 1. Saneamento

As regras são aplicadas nesta ordem; cada linha mostra quantas guias a regra removeu.
Os limites de R$/m² extremo foram calculados **no treino** e aplicados iguais ao teste.

### Treino (guias pagas em 2025)
{tabela_md(cont_treino)}

### Teste (guias pagas em 2026, até ago/2026)
{tabela_md(cont_teste)}

**Observações**
- **Data de transação**: corte em {config.DATA_TRANSACAO_MINIMA} (decisão do usuário em 19/11/2026).
  Assim todo mês do índice tem pelo menos 600 vendas. No treino também saem as guias com transação
  posterior a {config.DATA_TRANSACAO_MAXIMA_TREINO}, que pertencem ao período de teste.
- **Vendas em lote** (mesmo edifício, mesma data, mesmo preço, 2 ou mais SQL): removidas inteiras
  (decisão do usuário). Em cerca de 30% desses lotes o preço é igual para áreas diferentes, sinal de
  preço rateado. Afetam sobretudo o **comercial** (28% das guias comerciais do treino).
- **R$/m² extremo**: limites {lim_txt}. A regra não removeu nada porque **os CSVs já vieram podados**:
  no treino bruto o R$/m² vai de R$ {vu_bruto.min():,.0f} a R$ {vu_bruto.max():,.0f} e a razão preço/VVR de
  {bruto_treino.price_to_assessed_ratio.min():.2f} a {bruto_treino.price_to_assessed_ratio.max():.2f}. Houve, portanto, um
  saneamento anterior (no preparo do hackathon) cujas regras não conhecemos. Fica registrado como limitação.
- Área de referência = área construída do IPTU em 100% das guias. Para apartamentos ela **inclui a área
  comum** (mediana ≈ 102 m²): o R$/m² daqui não é comparável ao R$/m² de anúncio (área privativa).
- `ln_unit_price` confere com ln(preço / área de referência) (diferença máxima 0,00005, arredondamento).

## 2. Resumo descritivo (treino saneado)

{tabela_md(resumo_descritivo(treino))}

## 3. O problema do "mesmo prédio"

- {conc['pct_vendas_predio_5mais']:.1f}% das vendas estão em prédios (building_group) com 5 ou mais vendas.
- Em {conc['pct_aptos_10_vizinhos_distancia_zero']:.1f}% dos apartamentos, os **10 vizinhos mais próximos estão
  a distância zero** (mesma coordenada = mesmo prédio). Uma validação cruzada aleatória coloca o vizinho
  de andar no treino e o imóvel no teste: o erro parece menor do que é. Ver `validacao.md`.

## 4. Os `spatial_block` do hackathon

- {sb['pct_no_centroide_mais_proximo']:.2f}% das vendas estão no bloco cujo centróide é o mais próximo:
  os blocos são **agrupamentos k-means de 10 regiões** sobre as coordenadas.
- Quadras divididas entre blocos: {sb['quadras_divididas']}; edifícios divididos: {sb['edificios_divididos']}.
- Vendas por bloco: {sb['vendas_por_bloco']}.
- São regiões grandes (19 a 50 setores fiscais cada). Deixar uma de fora é avaliar uma região **sem nenhum
  dado dela**. Por isso ficaram só como teste de estresse; a validação espacial principal usa uma
  **grade de {config.TAMANHO_CELULA_M} m** em {config.N_FOLDS} folds (decisão do usuário).

## 5. Andar extraído do complemento (apartamentos, treino + teste)

Taxa de sucesso: **{100 * ap['andar'].notna().mean():.1f}%** dos apartamentos.

{tabela_md(tab_andar)}

Conferência: nos {conferivel.sum()} apartamentos em que o andar está escrito por extenso **e** há número de
unidade, a regra numérica acerta **{acerto_andar:.1f}%**. A regra completa está documentada em
`avm/dados.py` (função `extrair_andar`).

## 6. Índice temporal de preços

Modelo hedônico por tipologia: ln(R$/m²) explicado pelas características, pelo setor fiscal e por uma
dummy para cada mês (data-base dez/2025 = 100). A linha tracejada é a tendência log-linear
(um único coeficiente de tempo), que é a usada para **projetar** os preços de 2026.

![Índice temporal](figuras/indice_temporal.png)

{tabela_md(tab_tend)}

Tabela mês a mês: `relatorios/indice_temporal.csv`.
"""
    (config.PASTA_RELATORIOS / "dados.md").write_text(texto, encoding="utf-8")
    print(f"Treino: {len(treino):,} guias | Teste: {len(teste):,} guias")
    print(tabela_md(tab_tend))
    print("Relatório: relatorios/dados.md")


if __name__ == "__main__":
    main()
