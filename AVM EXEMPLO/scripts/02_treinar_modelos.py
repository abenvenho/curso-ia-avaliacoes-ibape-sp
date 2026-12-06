"""
ETAPA 2 — Treinar os modelos.

Para cada tipologia (apartamento, casa, comercial):
  1. Ajusta os modelos finais em TODO o treino 2025: linear A, linear B,
     CatBoost, SAR (duas variantes de W) e as versões "ingênuas" no tempo.
  2. Gera os diagnósticos (estilo NBR 14653-2 para o linear; ρ e efeitos
     para o SAR; I de Moran dos resíduos; mapas LISA).
  3. Faz a validação cruzada PRINCIPAL (grade de 1 km, 5 folds) para obter
     previsões fora do fold, que servem para:
       - escolher a variante de W do SAR;
       - estimar os pesos do ensemble (NNLS);
       - calibrar os intervalos conformais.
Grava modelos_treinados/<tipologia>/ e relatorios/modelos.md.

Como rodar (na pasta do projeto):
    ~/.venvs/avm-ibape/bin/python scripts/02_treinar_modelos.py
"""
import contextlib
import io
import json
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from avm import config, espacial, intervalos, validacao
from avm.modelos.ensemble import MODELOS_PADRAO, ConjuntoDeModelos, PesosEnsemble
from avm.modelos.sar import comparar_ml_2sls
from avm.relatorio import numero_br, tabela_md

FIGURAS = config.PASTA_RELATORIOS / "figuras"
CORES_LISA = {"alto-alto": "#d7191c", "baixo-baixo": "#2c7bb6", "alto-baixo": "#fdae61",
              "baixo-alto": "#abd9e9", "não significativo": "#dddddd"}


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


# ---------------------------------------------------------------------------
# Figuras
# ---------------------------------------------------------------------------
def figura_lisa(df, quadrantes, titulo, arquivo):
    fig, ax = plt.subplots(figsize=(6.5, 7))
    ordem = ["não significativo", "baixo-alto", "alto-baixo", "baixo-baixo", "alto-alto"]
    for q in ordem:
        m = quadrantes == q
        ax.scatter(df.loc[m, "x_utm"], df.loc[m, "y_utm"], s=2, c=CORES_LISA[q],
                   label=f"{q} ({m.sum():,})".replace(",", "."), linewidths=0)
    ax.set_aspect("equal")
    ax.set_xticks([]); ax.set_yticks([])
    ax.set_title(titulo, fontsize=10)
    ax.legend(markerscale=5, fontsize=7, loc="lower left")
    fig.tight_layout()
    fig.savefig(FIGURAS / arquivo, dpi=120)
    plt.close(fig)


def figura_residuos(modelo, diag, titulo, arquivo):
    r = modelo.resultado_
    fig, ax = plt.subplots(2, 2, figsize=(10, 7.5))
    ax[0, 0].scatter(r.fittedvalues, r.resid, s=1, alpha=0.25)
    ax[0, 0].axhline(0, color="k", lw=0.8)
    ax[0, 0].set(xlabel="ln(R$/m²) ajustado", ylabel="resíduo", title="Resíduos × ajustados")
    stats.probplot(r.resid, dist="norm", plot=ax[0, 1])
    ax[0, 1].set_title("Gráfico QQ (normalidade)")
    ax[1, 0].hist(r.resid, bins=80, color="#4c72b0")
    ax[1, 0].set(xlabel="resíduo", title="Histograma dos resíduos")
    ax[1, 1].plot(diag["cook"], lw=0.4)
    ax[1, 1].axhline(4 / diag["n"], color="r", lw=0.8, label="4/n")
    ax[1, 1].set(xlabel="observação", ylabel="D de Cook", title="Distância de Cook")
    ax[1, 1].legend()
    fig.suptitle(titulo)
    fig.tight_layout()
    fig.savefig(FIGURAS / arquivo, dpi=110)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Diagnósticos de uma tipologia
# ---------------------------------------------------------------------------
def diagnosticar(tip, df, conjunto):
    nome = config.NOME_TIPOLOGIA[tip]
    w = espacial.w_knn(df)                  # mesma régua para todos os resíduos
    out = {}

    # Linear A e B
    for chave in ["linear_A", "linear_B"]:
        m = conjunto.modelos_[chave]
        d = m.diagnosticos()
        residuos = m.resultado_.resid
        mor = espacial.moran(residuos, w)
        quad = espacial.lisa(residuos, w)
        versao = "A (sem localização)" if chave == "linear_A" else "B (efeito fixo de setor)"
        figura_lisa(df, quad, f"LISA dos resíduos — linear {versao} — {nome}",
                    f"lisa_{tip}_{chave}.png")
        out[chave] = {"diag": d, "moran": mor, "coef": m.tabela_coeficientes(), "vif": m.vif()}
        if chave == "linear_B":
            figura_residuos(m, d, f"Diagnóstico dos resíduos — linear B — {nome}",
                            f"residuos_{tip}_linear_B.png")
            setores = m.resultado_.params[m.resultado_.params.index.str.startswith("setor[")]
            out[chave]["setores"] = {
                "n_dummies": len(setores),
                "efeito_min_%": 100 * (np.exp(setores.min()) - 1),
                "efeito_p5_%": 100 * (np.exp(setores.quantile(.05)) - 1),
                "efeito_mediana_%": 100 * (np.exp(setores.median()) - 1),
                "efeito_p95_%": 100 * (np.exp(setores.quantile(.95)) - 1),
                "efeito_max_%": 100 * (np.exp(setores.max()) - 1),
                "referencia": m.construtor.referencia_["setor"],
            }

    # SAR (duas variantes)
    for chave in ["sar", "sar_outros_predios"]:
        m = conjunto.modelos_[chave]
        out[chave] = {"rho": m.rho_, "ep_rho": float(m.erro_padrao_["rho"]),
                      "estimador": m.estimador_, "rho_2sls": m.rho_2sls_,
                      "pseudo_r2": m.pseudo_r2_, "moran": espacial.moran(m.residuos_, w),
                      "efeitos": m.efeitos_totais()}
    with contextlib.redirect_stdout(io.StringIO()):
        out["ml_vs_2sls"] = comparar_ml_2sls(df, tip, conjunto.correcao_)

    # CatBoost
    cat = conjunto.modelos_["catboost"]
    out["catboost"] = {"iteracoes": cat.melhor_iteracao_,
                       "importancias": pd.Series(cat.importancias()).sort_values(ascending=False)}
    # SHAP global (amostra de até 2.000 vendas) para o app
    amostra = df.sample(n=min(2000, len(df)), random_state=config.SEED)
    valores_shap = cat.shap(amostra)
    out["catboost"]["shap_global"] = {
        "variaveis": cat.variaveis, "shap": valores_shap[:, :-1], "base": float(valores_shap[0, -1]),
        "valores": amostra[cat.variaveis].reset_index(drop=True)}
    return out


def diagnosticos_para_app(diag):
    """Cópia dos diagnósticos sem os vetores grandes (distância de Cook)."""
    leve = {}
    for chave, valor in diag.items():
        if isinstance(valor, dict) and "diag" in valor:
            valor = dict(valor)
            valor["diag"] = {k: v for k, v in valor["diag"].items() if k != "cook"}
        leve[chave] = valor
    return leve


# ---------------------------------------------------------------------------
# Relatório
# ---------------------------------------------------------------------------
def secao_tipologia(tip, diag, escolha_sar, mdape_sar, pesos, conformais, oof_metricas):
    nome = config.NOME_TIPOLOGIA[tip]
    lA, lB = diag["linear_A"], diag["linear_B"]
    d = lB["diag"]

    estat = pd.DataFrame(dtype=object, data=[
        {"estatística": "n (vendas)", "linear A": lA["diag"]["n"], "linear B": d["n"]},
        {"estatística": "k (parâmetros)", "linear A": lA["diag"]["k"], "linear B": d["k"]},
        {"estatística": "R²", "linear A": lA["diag"]["r2"], "linear B": d["r2"]},
        {"estatística": "R² ajustado", "linear A": lA["diag"]["r2_ajustado"], "linear B": d["r2_ajustado"]},
        {"estatística": "F", "linear A": lA["diag"]["F"], "linear B": d["F"]},
        {"estatística": "erro-padrão dos resíduos (ln)", "linear A": lA["diag"]["erro_padrao_residuos"],
         "linear B": d["erro_padrao_residuos"]},
        {"estatística": "Jarque-Bera (p)", "linear A": lA["diag"]["p_jarque_bera"], "linear B": d["p_jarque_bera"]},
        {"estatística": "Breusch-Pagan (p)", "linear A": lA["diag"]["p_breusch_pagan"],
         "linear B": d["p_breusch_pagan"]},
        {"estatística": "vendas com D de Cook > 4/n", "linear A": lA["diag"]["n_cook_acima_4n"],
         "linear B": d["n_cook_acima_4n"]},
        {"estatística": "I de Moran dos resíduos", "linear A": lA["moran"]["I"], "linear B": lB["moran"]["I"]},
        {"estatística": "z do I de Moran", "linear A": lA["moran"]["z"], "linear B": lB["moran"]["z"]},
    ])
    coef = lB["coef"].reset_index().rename(columns={"index": "variável"})
    coef = coef[["variável", "coeficiente", "erro_padrao", "t", "p_valor", "efeito_pct"]]
    coef.columns = ["variável", "coeficiente", "erro-padrão", "t", "p-valor", "efeito (%)"]
    coef.loc[coef["variável"] == "const", "efeito (%)"] = np.nan
    vif = pd.DataFrame({"variável": lB["vif"].index, "VIF": lB["vif"].values})
    s = lB["setores"]

    sar_tab = pd.DataFrame([
        {"variante de W": "10 vizinhos mais próximos (pode ser o mesmo prédio)",
         "estimador": diag["sar"]["estimador"], "ρ do 2SLS": diag["sar"]["rho_2sls"],
         "ρ": diag["sar"]["rho"], "erro-padrão de ρ": diag["sar"]["ep_rho"],
         "pseudo-R²": diag["sar"]["pseudo_r2"], "I de Moran dos resíduos": diag["sar"]["moran"]["I"],
         "MdAPE fora do fold (%)": mdape_sar["sar"]},
        {"variante de W": "10 vizinhos mais próximos de OUTROS prédios",
         "estimador": diag["sar_outros_predios"]["estimador"],
         "ρ do 2SLS": diag["sar_outros_predios"]["rho_2sls"],
         "ρ": diag["sar_outros_predios"]["rho"], "erro-padrão de ρ": diag["sar_outros_predios"]["ep_rho"],
         "pseudo-R²": diag["sar_outros_predios"]["pseudo_r2"],
         "I de Moran dos resíduos": diag["sar_outros_predios"]["moran"]["I"],
         "MdAPE fora do fold (%)": mdape_sar["sar_outros_predios"]},
    ])
    nota_ml = ""
    if (sar_tab["estimador"] == "ML").any():
        nota_ml = ("\n**Atenção:** o 2SLS deu ρ fora do intervalo admissível (−1, 1) — um processo "
                   "\"explosivo\", em que o efeito total β/(1−ρ) troca de sinal. A hipótese dos "
                   "instrumentos (as características dos vizinhos só afetam o meu preço através do preço "
                   "deles) foi refutada por estes dados. O modelo foi reestimado por máxima "
                   "verossimilhança (ML), que não usa instrumentos.\n")
    ef = diag[escolha_sar]["efeitos"].reset_index().rename(columns={"index": "variável"})
    ef = ef[~ef["variável"].str.startswith(("padrao[", "uso["))]
    ef = ef[["variável", "beta", "efeito_total", "beta_pct", "efeito_total_pct"]]
    ef.columns = ["variável", "β", "efeito total β/(1−ρ)", "β (%)", "efeito total (%)"]
    ml = diag["ml_vs_2sls"]

    imp = diag["catboost"]["importancias"].reset_index()
    imp.columns = ["variável", "importância (%)"]

    tab_pesos = pd.DataFrame({"modelo": pesos.pesos_.index, "peso NNLS": pesos.pesos_.values})
    tab_oof = pd.DataFrame(oof_metricas).T.reset_index().rename(columns={"index": "modelo"})
    tab_oof = tab_oof[["modelo", "MdAPE_%", "dentro_20%", "COD", "R2_ln"]]
    tab_oof.columns = ["modelo", "MdAPE (%)", "dentro de ±20% (%)", "COD", "R² (ln)"]

    linhas_conf = []
    for (variante, nivel), obj in conformais.items():
        if variante == "global":
            margem = (f"q = {numero_br(obj.q_)} → −{100 * (1 - np.exp(-obj.q_)):.0f}% / "
                      f"+{100 * (np.exp(obj.q_) - 1):.0f}%")
        elif variante == "mondrian_padrao":
            margem = "; ".join(f"{g}: {numero_br(q)}" for g, q in sorted(obj.q_.items()))
        else:
            margem = f"q = {numero_br(obj.q_)} × dispersão local"
        linhas_conf.append({"variante": variante, "nível": f"{int(round(100 * nivel))}%",
                            "margem (ln)": margem})
    tab_conf = pd.DataFrame(linhas_conf)

    return f"""
## {nome}

### Regressão linear — versões A e B

{tabela_md(estat)}

- **Normalidade** (Jarque-Bera) e **homocedasticidade** (Breusch-Pagan) são rejeitadas, como é comum
  com dezenas de milhares de dados: os testes detectam desvios pequenos. Os gráficos abaixo mostram o
  tamanho do desvio. Por isso os intervalos do ensemble usam predição conformal, que não supõe normalidade.
- **I de Moran dos resíduos**: a versão A (sem localização) deixa muita estrutura espacial nos resíduos.
  O efeito fixo de setor (B) reduz, mas não elimina: sobra a variação **dentro** do setor, sobretudo
  entre unidades do mesmo prédio. Mapas LISA: `figuras/lisa_{tip}_linear_A.png` e `figuras/lisa_{tip}_linear_B.png`.

![LISA linear A](figuras/lisa_{tip}_linear_A.png)
![LISA linear B](figuras/lisa_{tip}_linear_B.png)

**Coeficientes do linear B** (sem os {s['n_dummies']} efeitos de setor). "Efeito (%)" = e^β − 1:
variação no R$/m² por unidade da variável. Para variáveis em ln (área, terreno, distância) o β é uma
elasticidade: dobrar a área muda o R$/m² em (2^β − 1).

{tabela_md(coef)}

Efeitos de setor fiscal (em relação ao setor de referência {s['referencia']}): mínimo {numero_br(s['efeito_min_%'], 0)}%,
p5 {numero_br(s['efeito_p5_%'], 0)}%, mediana {numero_br(s['efeito_mediana_%'], 0)}%, p95 {numero_br(s['efeito_p95_%'], 0)}%,
máximo {numero_br(s['efeito_max_%'], 0)}%.

**VIF** das variáveis numéricas (acima de 10 indica multicolinearidade forte; idade e idade² são
colineares por construção, o que não prejudica a previsão):

{tabela_md(vif)}

![Resíduos linear B](figuras/residuos_{tip}_linear_B.png)

### SAR (defasagem espacial)

{tabela_md(sar_tab)}
{nota_ml}
Variante usada no ensemble (menor MdAPE fora do fold, regra fixada antes de ver o resultado):
**{escolha_sar}**. I de Moran dos resíduos **antes** (linear A, mesmas características, sem localização):
{numero_br(lA['moran']['I'])}; **depois** (SAR escolhido): {numero_br(diag[escolha_sar]['moran']['I'])}.

Coeficientes e efeito total da variante escolhida (o efeito total soma o efeito direto ao
"transbordamento" pelos vizinhos):

{tabela_md(ef)}

**ML × 2SLS** (subamostra de {numero_br(ml['n'])} vendas, mesma W): ρ por máxima verossimilhança =
{numero_br(ml['rho_ML'])}; ρ por 2SLS = {numero_br(ml['rho_2SLS'])}.

### CatBoost

Árvores escolhidas pelo early stopping espacial interno: {diag['catboost']['iteracoes']} (o modelo final
usa 15% a mais, treinado com todos os dados). Importância das variáveis:

{tabela_md(imp)}

### Ensemble e intervalos (calibrados na validação por grade de 1 km)

Desempenho fora do fold (grade de 1 km, 5 folds):

{tabela_md(tab_oof)}

Pesos do ensemble (NNLS, somam 1):

{tabela_md(tab_pesos)}

Margens conformais (em ln; o intervalo em R$ é assimétrico: e^(ŷ−q) a e^(ŷ+q)):

{tabela_md(tab_conf)}
"""


# ---------------------------------------------------------------------------
def main():
    FIGURAS.mkdir(parents=True, exist_ok=True)
    config.PASTA_MODELOS.mkdir(exist_ok=True)
    treino = pd.read_parquet(config.PASTA_CACHE / "dados_treino.parquet")
    secoes, resumo_geral = [], {}

    for tip in config.TIPOLOGIAS:
        df = treino[treino.property_type == tip].reset_index(drop=True)
        log(f"{config.NOME_TIPOLOGIA[tip]}: {len(df):,} vendas")
        pasta = config.PASTA_MODELOS / tip
        pasta.mkdir(exist_ok=True)

        # 1) Modelos finais (todo o treino), incluindo as versões ingênuas no tempo
        log("  ajustando modelos finais...")
        final = ConjuntoDeModelos(tip, MODELOS_PADRAO, incluir_ingenuos=True,
                                  refit_catboost=True).fit(df)

        # 2) Diagnósticos
        log("  diagnósticos (NBR, Moran, LISA, SAR, ML×2SLS)...")
        diag = diagnosticar(tip, df, final)

        # 3) Validação cruzada principal: grade de 1 km
        log("  validação cruzada por grade de 1 km (5 folds)...")
        oof = validacao.prever_fora_do_fold(
            df, "grade_1km", lambda: ConjuntoDeModelos(tip, MODELOS_PADRAO))
        met = {m: validacao.metricas_de_ln(df, oof[m]) for m in MODELOS_PADRAO}
        mdape_sar = {m: met[m]["MdAPE_%"] for m in ["sar", "sar_outros_predios"]}
        escolha_sar = min(mdape_sar, key=mdape_sar.get)

        modelos_ens = ["linear_B", "catboost", escolha_sar]
        pesos = PesosEnsemble(modelos_ens).fit(oof, df["y"])
        oof["ensemble"] = pesos.predict(oof)
        oof["media_simples"] = pesos.predict_media_simples(oof)
        met["ensemble"] = validacao.metricas_de_ln(df, oof["ensemble"])
        met["media_simples"] = validacao.metricas_de_ln(df, oof["media_simples"])

        residuos = df["y"].to_numpy() - oof["ensemble"].to_numpy()
        conformais = intervalos.ajustar_conformais(residuos, df)

        # 4) Gravação
        joblib.dump(final, pasta / "conjunto_final.joblib", compress=3)
        joblib.dump({"pesos": pesos, "conformais": conformais, "sar_escolhido": escolha_sar},
                    pasta / "ensemble_e_intervalos.joblib", compress=3)
        joblib.dump({**diagnosticos_para_app(diag), "metricas_oof": met, "mdape_sar": mdape_sar},
                    pasta / "diagnosticos.joblib", compress=3)
        colunas = ["cadastral_key_sql", "building_group", "celula", "spatial_block", "x_utm", "y_utm",
                   "faixa_padrao", "y", "t", "declared_price_brl", "reference_area_m2"]
        pd.concat([df[colunas], oof], axis=1).to_parquet(
            config.PASTA_CACHE / f"oof_grade_1km_{tip}.parquet")
        resumo = {"n_treino": len(df), "taxa_mensal_tempo": final.correcao_.taxa_mensal,
                  "sar_escolhido": escolha_sar, "pesos": pesos.pesos_.round(4).to_dict(),
                  "mdape_oof_grade": {k: round(v["MdAPE_%"], 2) for k, v in met.items()}}
        (pasta / "resumo.json").write_text(json.dumps(resumo, indent=2, ensure_ascii=False))
        resumo_geral[tip] = resumo
        log(f"  pesos {resumo['pesos']} | MdAPE ensemble {met['ensemble']['MdAPE_%']:.1f}%")

        secoes.append(secao_tipologia(tip, diag, escolha_sar, mdape_sar, pesos, conformais, met))

    cabecalho = f"""# Etapa 2 — Modelos ajustados e diagnósticos

Gerado por `scripts/02_treinar_modelos.py`. Semente = {config.SEED}. Alvo de todos os modelos:
y = ln(R$/m²). Estimativa em R$ = e^ŷ × área. Como ŷ é a média de um logaritmo, e^ŷ estima a
**mediana** condicional do R$/m², não a média (a média seria e^ŷ × fator de correção, ex. "smearing"
de Duan). Em avaliação a mediana é a referência natural, então não aplicamos a correção.

Modelos por tipologia:
- **Linear A**: características + tendência temporal, sem localização.
- **Linear B**: A + efeito fixo de setor fiscal. O coeficiente de tempo do linear B é o índice
  usado para levar os preços à data-base (dez/2025) nos demais modelos.
- **CatBoost**: características + coordenadas (originais e rotacionadas 45°) + setor, padrão e uso
  como categorias, treinado na data-base.
- **SAR**: características + ρ·Wy (W = 10 vizinhos, padronizada na linha), treinado na data-base.
  Duas variantes de W testadas; o ensemble usa a de menor erro fora do fold.
- **Ensemble**: combinação com pesos NNLS (≥ 0, somam 1) de linear B, CatBoost e SAR, estimados
  sobre previsões fora do fold da grade de 1 km.
"""
    (config.PASTA_RELATORIOS / "modelos.md").write_text(cabecalho + "\n".join(secoes), encoding="utf-8")
    log("Relatório: relatorios/modelos.md")
    print(json.dumps(resumo_geral, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
