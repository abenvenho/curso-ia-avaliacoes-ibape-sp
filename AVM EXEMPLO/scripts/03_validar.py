"""
ETAPA 3 — Validar.

Para cada tipologia:
  1. Validação cruzada nos esquemas aleatório, agrupado por prédio e pelas 10
     regiões do hackathon (a da grade de 1 km já veio do script 02).
  2. Teste temporal: modelos treinados em 2025 avaliados nas vendas de 2026,
     com e sem a correção temporal.
  3. Cobertura empírica dos intervalos (conformal e clássico do linear) no
     teste 2026, e grau de precisão da NBR 14653-2.
Grava relatorios/validacao.md e relatorios/validacao.csv.

Como rodar (na pasta do projeto, depois do 01 e do 02):
    ~/.venvs/avm-ibape/bin/python scripts/03_validar.py
"""
import sys
import time
import warnings
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
warnings.filterwarnings("ignore")

import joblib
import numpy as np
import pandas as pd

from avm import config, intervalos, validacao
from avm.dados import rotulo_mes
from avm.modelos.ensemble import MODELOS_PADRAO, ConjuntoDeModelos, versao_ingenua
from avm.relatorio import numero_br, tabela_md
from avm.validacao import NOME_ESQUEMA

NOME_MODELO = {
    "linear_A": "Linear A (sem localização)", "linear_B": "Linear B (setor fiscal)",
    "catboost": "CatBoost", "sar": "SAR (W: 10 vizinhos)",
    "sar_outros_predios": "SAR (W: 10 vizinhos de outros prédios)",
    "ensemble": "Ensemble (NNLS)", "media_simples": "Média simples dos 3",
}
COLUNAS_MET = {"nivel_mediana_razao": "nível (mediana da razão)", "MdAPE_%": "MdAPE (%)",
               "MAPE_%": "MAPE (%)", "dentro_10%": "±10% (%)", "dentro_20%": "±20% (%)",
               "COD": "COD", "PRD": "PRD", "R2_ln": "R² (ln)"}
# NBR 14653-2:2011, grau de precisão pela amplitude do IC 80% / estimativa central
FAIXAS_PRECISAO = [(0.30, "III"), (0.40, "II"), (0.50, "I")]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def grau_precisao(amplitude_relativa):
    for limite, grau in FAIXAS_PRECISAO:
        if amplitude_relativa <= limite:
            return grau
    return "fora (> 50%)"


def metricas_modelos(df, previsoes, modelos):
    return {m: validacao.metricas_de_ln(df, previsoes[m]) for m in modelos}


def validar_tipologia(tip, treino, teste):
    nome = config.NOME_TIPOLOGIA[tip]
    pasta = config.PASTA_MODELOS / tip
    final = joblib.load(pasta / "conjunto_final.joblib")
    extra = joblib.load(pasta / "ensemble_e_intervalos.joblib")
    pesos, conformais, sar_escolhido = extra["pesos"], extra["conformais"], extra["sar_escolhido"]
    modelos_ind = ["linear_A", "linear_B", "catboost", "sar", "sar_outros_predios"]
    linhas = []   # formato longo para o CSV

    def registrar(esquema, mets):
        for modelo, m in mets.items():
            linhas.append({"tipologia": tip, "esquema": esquema, "modelo": modelo, **m})

    # ------------------------------------------------------------------
    # 1) Validação cruzada
    # ------------------------------------------------------------------
    oofs = {"grade_1km": pd.read_parquet(config.PASTA_CACHE / f"oof_grade_1km_{tip}.parquet")}
    for esquema in ["aleatoria", "edificio", "regioes_hackathon"]:
        log(f"  {nome}: validação {esquema}...")
        oof = validacao.prever_fora_do_fold(
            treino, esquema, lambda: ConjuntoDeModelos(tip, MODELOS_PADRAO))
        oofs[esquema] = oof
    for esquema, oof in oofs.items():
        oof = oof.copy()
        oof["ensemble"] = pesos.predict(oof)        # pesos fixos, estimados na grade de 1 km
        oof["media_simples"] = pesos.predict_media_simples(oof)
        registrar(esquema, metricas_modelos(treino, oof, modelos_ind + ["ensemble", "media_simples"]))

    # ------------------------------------------------------------------
    # 2) Teste temporal 2025 -> 2026
    # ------------------------------------------------------------------
    log(f"  {nome}: teste temporal 2026...")
    prev = final.predict(teste)
    prev["ensemble"] = pesos.predict(prev)
    prev["media_simples"] = pesos.predict_media_simples(prev)
    pesos_ingenuos = pd.Series(pesos.pesos_.values, index=[versao_ingenua(m) for m in pesos.modelos])
    prev["ensemble_ingenuo"] = prev[pesos_ingenuos.index].to_numpy() @ pesos_ingenuos.to_numpy()
    mets_temp = metricas_modelos(teste, prev, modelos_ind + ["ensemble", "media_simples"])
    registrar("temporal", mets_temp)

    # Efeito da correção temporal (corrigido × ingênuo)
    corr_tempo = []
    pares = [("linear_B", "linear_B_ingenuo"), ("catboost", "catboost_ingenuo"),
             (sar_escolhido, versao_ingenua(sar_escolhido)), ("ensemble", "ensemble_ingenuo")]
    for corrigido, ingenuo in pares:
        mc = validacao.metricas_de_ln(teste, prev[corrigido])
        mi = validacao.metricas_de_ln(teste, prev[ingenuo])
        corr_tempo.append({"tipologia": nome, "modelo": NOME_MODELO.get(corrigido, corrigido),
                           "nível ingênuo": mi["nivel_mediana_razao"],
                           "nível corrigido": mc["nivel_mediana_razao"],
                           "MdAPE ingênuo (%)": mi["MdAPE_%"], "MdAPE corrigido (%)": mc["MdAPE_%"]})

    # Diagnóstico A POSTERIORI (usa o teste!): se soubéssemos o nível de 2026
    deslocamento = float(np.median(teste["y"] - prev["ensemble"]))
    m_post = validacao.metricas_de_ln(teste, prev["ensemble"] + deslocamento)
    a_posteriori = {"tipologia": nome, "deslocamento_ln": deslocamento,
                    "deslocamento_%": 100 * (np.exp(deslocamento) - 1),
                    "MdAPE ensemble (%)": mets_temp["ensemble"]["MdAPE_%"],
                    "MdAPE com nível conhecido (%)": m_post["MdAPE_%"]}

    # Prédio já visto no treino? (no uso real, o avaliador costuma ter vendas
    # anteriores no mesmo prédio; na validação por grade de 1 km, nunca)
    visto = teste["building_group"].isin(set(treino["building_group"])).to_numpy()
    m_visto = validacao.metricas_de_ln(teste[visto], prev["ensemble"][visto])
    m_novo = validacao.metricas_de_ln(teste[~visto], prev["ensemble"][~visto])
    predio_visto = {"tipologia": nome, "% do teste em prédio com venda em 2025": 100 * visto.mean(),
                    "MdAPE prédio já visto (%)": m_visto["MdAPE_%"],
                    "MdAPE prédio novo (%)": m_novo["MdAPE_%"],
                    "MdAPE grade 1 km (%)": validacao.metricas_de_ln(
                        treino, pesos.predict(oofs["grade_1km"]))["MdAPE_%"]}

    # Nível mês a mês no teste (só meses com pelo menos 30 vendas)
    razao = np.exp(prev["ensemble"] - teste["y"])
    por_mes = (pd.DataFrame({"mes": teste["month_index"].astype(int), "razao": razao})
               .groupby("mes")["razao"].agg(["size", "median"]).reset_index())
    por_mes = por_mes[por_mes["size"] >= 30]
    por_mes["tipologia"] = nome

    # ------------------------------------------------------------------
    # 3) Intervalos: cobertura (validação cruzada e teste 2026)
    # ------------------------------------------------------------------
    oof_g = oofs["grade_1km"]
    y_hat_cv = pesos.predict(oof_g)
    cobertura = []
    for (variante, nivel), conf in conformais.items():
        cv = intervalos.avaliar_cobertura(conf, treino["y"], y_hat_cv, treino)
        tt = intervalos.avaliar_cobertura(conf, teste["y"], prev["ensemble"].to_numpy(), teste)
        tt_pos = intervalos.avaliar_cobertura(conf, teste["y"],
                                              prev["ensemble"].to_numpy() + deslocamento, teste)
        cobertura.append({"tipologia": nome, "intervalo": f"conformal {variante}",
                          "nível prometido": f"{int(round(100 * nivel))}%",
                          "cobertura CV grade 1 km (%)": cv["cobertura_%"],
                          "cobertura teste 2026 (%)": tt["cobertura_%"],
                          "cobertura 2026 com nível conhecido (%)": tt_pos["cobertura_%"],
                          "amplitude mediana (% do valor)": tt["amplitude_mediana_%"]})
    lin_b = final.modelos_["linear_B"]
    for nivel in config.NIVEIS_INTERVALO:
        iv = lin_b.intervalos(teste, nivel)
        y = teste["y"].to_numpy()
        cob = np.mean((y >= iv["ip_inf"]) & (y <= iv["ip_sup"]))
        cob_ic = np.mean((y >= iv["ic_inf"]) & (y <= iv["ic_sup"]))
        amp = np.median((np.exp(iv["ip_sup"]) - np.exp(iv["ip_inf"])) / np.exp(iv["y_hat"]))
        cobertura.append({"tipologia": nome, "intervalo": "linear B — predição clássico (t)",
                          "nível prometido": f"{int(round(100 * nivel))}%",
                          "cobertura CV grade 1 km (%)": np.nan,
                          "cobertura teste 2026 (%)": 100 * cob,
                          "cobertura 2026 com nível conhecido (%)": np.nan,
                          "amplitude mediana (% do valor)": 100 * amp})
        cobertura.append({"tipologia": nome, "intervalo": "linear B — IC da média (NÃO é p/ um imóvel)",
                          "nível prometido": f"{int(round(100 * nivel))}%",
                          "cobertura CV grade 1 km (%)": np.nan,
                          "cobertura teste 2026 (%)": 100 * cob_ic,
                          "cobertura 2026 com nível conhecido (%)": np.nan,
                          "amplitude mediana (% do valor)": 100 *
                          np.median((np.exp(iv["ic_sup"]) - np.exp(iv["ic_inf"])) / np.exp(iv["y_hat"]))})

    # Grau de precisão NBR (IC 80% da estimativa central, linear B)
    iv80 = lin_b.intervalos(teste, 0.80)
    amp_ic = (np.exp(iv80["ic_sup"]) - np.exp(iv80["ic_inf"])) / np.exp(iv80["y_hat"])
    graus = amp_ic.map(grau_precisao).value_counts(normalize=True).mul(100)
    precisao = {"tipologia": nome, "amplitude IC80 mediana (%)": 100 * amp_ic.median(),
                **{f"grau {g} (%)": graus.get(g, 0.0) for g in ["III", "II", "I", "fora (> 50%)"]}}

    return {"linhas": linhas, "corr_tempo": corr_tempo, "a_posteriori": a_posteriori,
            "por_mes": por_mes, "cobertura": cobertura, "precisao": precisao,
            "predio_visto": predio_visto,
            "pesos": pesos.pesos_, "sar_escolhido": sar_escolhido,
            "taxa_mensal": final.correcao_.taxa_mensal}


# ---------------------------------------------------------------------------
# Relatório
# ---------------------------------------------------------------------------
def tabela_esquemas(res, metrica="MdAPE_%"):
    """Modelos × esquemas para uma métrica."""
    d = pd.DataFrame(res["linhas"])
    t = d.pivot(index="modelo", columns="esquema", values=metrica)
    ordem_esq = ["aleatoria", "edificio", "grade_1km", "regioes_hackathon", "temporal"]
    ordem_mod = ["linear_A", "linear_B", "catboost", "sar", "sar_outros_predios",
                 "media_simples", "ensemble"]
    t = t.loc[ordem_mod, ordem_esq]
    t.index = [NOME_MODELO[m] for m in t.index]
    t.columns = ["aleatória", "por prédio", "grade 1 km", "10 regiões", "temporal 2026"]
    return t.reset_index().rename(columns={"index": "modelo"})


def tabela_completa(res, esquema):
    d = pd.DataFrame(res["linhas"])
    d = d[d.esquema == esquema].set_index("modelo")
    ordem_mod = ["linear_A", "linear_B", "catboost", "sar", "sar_outros_predios",
                 "media_simples", "ensemble"]
    t = d.loc[ordem_mod, list(COLUNAS_MET)].rename(columns=COLUNAS_MET)
    t.index = [NOME_MODELO[m] for m in t.index]
    return t.reset_index().rename(columns={"index": "modelo"})


def leitura_automatica(resultados):
    """Frases de leitura geradas a partir dos números (para não contradizer a tabela)."""
    frases = []
    for tip, r in resultados.items():
        nome = config.NOME_TIPOLOGIA[tip]
        d = pd.DataFrame(r["linhas"]).set_index(["esquema", "modelo"])
        e = lambda esq, mod="ensemble": d.loc[(esq, mod), "MdAPE_%"]
        melhor_ind = min(["linear_B", "catboost", r["sar_escolhido"]], key=lambda m: e("grade_1km", m))
        ganho = e("grade_1km", melhor_ind) - e("grade_1km")
        frases.append(
            f"- **{nome}**: MdAPE do ensemble {numero_br(e('aleatoria'), 1)}% na validação aleatória, "
            f"{numero_br(e('edificio'), 1)}% agrupando por prédio, {numero_br(e('grade_1km'), 1)}% na grade "
            f"de 1 km, {numero_br(e('regioes_hackathon'), 1)}% nas 10 regiões e "
            f"{numero_br(e('temporal'), 1)}% no teste 2026. A validação aleatória subestima o erro "
            f"em {numero_br(e('grade_1km') - e('aleatoria'), 1)} pontos em relação à grade de 1 km.")
        p = r["pesos"]
        frases.append(
            f"  Pesos: " + ", ".join(f"{NOME_MODELO[m]} {numero_br(100 * v, 0)}%" for m, v in p.items())
            + f". Melhor modelo individual na grade: {NOME_MODELO[melhor_ind]}; o ensemble "
            + (f"ganha {numero_br(ganho, 1)} ponto(s) de MdAPE sobre ele."
               if ganho > 0.05 else "praticamente empata com ele (ganho < 0,05 ponto)."))
        nivel = d.loc[("temporal", "ensemble"), "nivel_mediana_razao"]
        prd = d.loc[("grade_1km", "ensemble"), "PRD"]
        frases.append(
            f"  No teste 2026 o nível (mediana previsto/preço) foi {numero_br(nivel, 3)}: o modelo treinado "
            f"em 2025 **subavalia** as vendas de 2026 em cerca de {numero_br(100 * (1 - nivel), 1)}%. "
            f"PRD = {numero_br(prd, 3)} na grade de 1 km: acima de 1,03, os imóveis caros saem "
            f"subavaliados e os baratos superavaliados (regressão à média, típica de AVM).")
        outro = "sar" if r["sar_escolhido"] == "sar_outros_predios" else "sar_outros_predios"
        if e("temporal", outro) < e("temporal", r["sar_escolhido"]) - 0.5:
            frases.append(
                f"  Variante de W do SAR: a escolhida pela grade de 1 km ({NOME_MODELO[r['sar_escolhido']]}) "
                f"é pior no teste 2026 ({numero_br(e('temporal', r['sar_escolhido']), 1)}% contra "
                f"{numero_br(e('temporal', outro), 1)}%). Qual W é \"melhor\" depende da pergunta: prédio novo "
                f"(grade) ou prédio que já teve vendas (uso real).")
        sar_peso = p.get(r["sar_escolhido"], 0)
        if sar_peso < 0.05:
            frases.append(f"  O SAR recebeu peso {numero_br(100 * sar_peso, 1)}%: nesta tipologia ele "
                          f"**não agrega** ao ensemble (resultado a registrar, não a esconder).")
    return "\n".join(frases)


def escrever_relatorio(resultados):
    todas = pd.concat([pd.DataFrame(r["linhas"]) for r in resultados.values()])
    todas.to_csv(config.PASTA_RELATORIOS / "validacao.csv", index=False)

    # resumo: ensemble por tipologia × esquema
    resumo = []
    for tip, r in resultados.items():
        t = tabela_esquemas(r).set_index("modelo").loc["Ensemble (NNLS)"]
        resumo.append({"tipologia": config.NOME_TIPOLOGIA[tip], **t.to_dict()})
    resumo = pd.DataFrame(resumo)

    pesos = pd.DataFrame([{"tipologia": config.NOME_TIPOLOGIA[t],
                           **{NOME_MODELO[m]: v for m, v in r["pesos"].items()}}
                          for t, r in resultados.items()]).fillna(0)
    corr_tempo = pd.DataFrame([x for r in resultados.values() for x in r["corr_tempo"]])
    a_post = pd.DataFrame([r["a_posteriori"] for r in resultados.values()])
    cobertura = pd.DataFrame([x for r in resultados.values() for x in r["cobertura"]])
    precisao = pd.DataFrame([r["precisao"] for r in resultados.values()])
    predio_visto = pd.DataFrame([r["predio_visto"] for r in resultados.values()])
    por_mes = pd.concat([r["por_mes"] for r in resultados.values()])
    por_mes = por_mes.pivot(index="mes", columns="tipologia", values="median").reset_index()
    por_mes["mes"] = por_mes["mes"].map(rotulo_mes)
    # tabelas estruturadas para o app (página "Ensemble e validação")
    pasta = config.PASTA_RELATORIOS
    cobertura.to_csv(pasta / "validacao_cobertura.csv", index=False)
    corr_tempo.to_csv(pasta / "validacao_tempo.csv", index=False)
    a_post.to_csv(pasta / "validacao_a_posteriori.csv", index=False)
    predio_visto.to_csv(pasta / "validacao_predio_visto.csv", index=False)
    precisao.to_csv(pasta / "validacao_precisao.csv", index=False)
    por_mes.to_csv(pasta / "validacao_nivel_mes.csv", index=False)
    pesos.to_csv(pasta / "validacao_pesos.csv", index=False)
    taxas = ", ".join(f"{config.NOME_TIPOLOGIA[t]} {numero_br(100 * (np.exp(12 * r['taxa_mensal']) - 1), 2)}%/ano"
                      for t, r in resultados.items())

    blocos_tip = []
    for tip, r in resultados.items():
        blocos_tip.append(f"""
### {config.NOME_TIPOLOGIA[tip]}

MdAPE (%) por modelo e esquema de validação:

{tabela_md(tabela_esquemas(r), casas=1)}

Todas as métricas — validação principal (grade de 1 km):

{tabela_md(tabela_completa(r, 'grade_1km'))}

Todas as métricas — teste temporal 2026:

{tabela_md(tabela_completa(r, 'temporal'))}
""")

    texto = f"""# Validação do AVM — Fase 1

Gerado por `scripts/03_validar.py`. Semente = {config.SEED}. Números de toda a tabela também em
`relatorios/validacao.csv`.

**Como ler.** Razão R = valor previsto / preço declarado. **MdAPE** = erro percentual mediano
(metade das vendas erra menos que isso). **Nível** = mediana de R (IAAO: 0,90 a 1,10; abaixo de 1 o
modelo subavalia). **COD** = dispersão das razões em torno da mediana (IAAO, residencial: até 15 em
áreas heterogêneas). **PRD** = viés por faixa de preço (IAAO: 0,98 a 1,03; acima disso os imóveis
caros saem subavaliados em relação aos baratos). **R² (ln)** = variância de ln(R$/m²) explicada.

Esquemas de validação:
- **Aleatória**: sorteia vendas. O vizinho de andar fica no treino e o imóvel no teste: vaza.
- **Por prédio**: nenhum prédio aparece no treino e no teste ao mesmo tempo.
- **Grade de 1 km** (principal): células de 1 km sorteadas em 5 folds. Simula avaliar um prédio novo
  num bairro conhecido. É dela que saem os pesos do ensemble e os intervalos conformais.
- **10 regiões** (estresse): deixa de fora uma região inteira da cidade (k-means do hackathon).
  O setor fiscal da venda retida quase nunca existe no treino; o linear B usa então o efeito médio.
- **Temporal**: modelos treinados com as vendas de 2025, avaliados nas vendas de 2026 (até ago/2026).

## 1. Resumo — ensemble, MdAPE (%) por esquema

{tabela_md(resumo, casas=1)}

{leitura_automatica(resultados)}

**Por que o teste 2026 erra menos que a grade de 1 km?** Porque no uso real o entorno do imóvel está
no treino: vizinhos a poucos metros e, muitas vezes, vendas anteriores no mesmo prédio (85% dos
apartamentos de 2026; só 8% das casas, que raramente repetem o lote). A grade de 1 km retira de
propósito o entorno imediato. O teste temporal mede o uso real; a grade mede o caso difícil (imóvel
num quarteirão sem nenhuma venda conhecida).

{tabela_md(predio_visto, casas=1)}

## 2. Pesos do ensemble (NNLS, estimados na grade de 1 km)

{tabela_md(pesos)}

## 3. Resultados por tipologia
{''.join(blocos_tip)}

## 4. Efeito da correção temporal no teste 2026

Estratégia: o coeficiente de tempo do linear B (tendência log-linear) leva os preços a dez/2025;
CatBoost e SAR são treinados nessa data-base e o índice é reaplicado na previsão. "Ingênuo" = o
CatBoost recebe o mês como variável (e repete o último trecho de 2025), o linear e o SAR ignoram o tempo.

Tendência estimada no treino 2025: {taxas}.

{tabela_md(corr_tempo)}

**Nível mês a mês no teste** (mediana de previsto/preço, ensemble corrigido):

{tabela_md(por_mes, casas=3)}

**Diagnóstico a posteriori** (usa o próprio teste; serve só para separar os dois tipos de erro, não é
um modelo utilizável): quanto o MdAPE cairia se soubéssemos de antemão o nível de preços de 2026.

{tabela_md(a_post)}

## 5. Intervalos — "prometeu X%, cobriu Y%"

Intervalos conformais do ensemble (calibrados nos resíduos fora do fold da grade de 1 km) e intervalos
clássicos do linear B (distribuição t). O **intervalo de confiança da média** (IC) responde "onde está
o valor médio de imóveis iguais a este" e **não** se destina a conter o preço de um imóvel; aparece aqui
só para mostrar a diferença em relação ao **intervalo de predição**.

{tabela_md(cobertura)}

## 6. Grau de precisão (NBR 14653-2) — linear B no teste 2026

Amplitude do IC 80% da estimativa central em relação à própria estimativa. Faixas adotadas (NBR
14653-2:2011; **conferir no texto vigente**): grau III ≤ 30%, II ≤ 40%, I ≤ 50%.

{tabela_md(precisao)}

Com dezenas de milhares de dados, o IC da média fica estreitíssimo e praticamente toda estimativa sai
com grau III, embora o erro típico de um imóvel individual (MdAPE acima) seja bem maior. O grau de
precisão mede a incerteza do **modelo**, não a do **preço** de um imóvel.
"""
    (config.PASTA_RELATORIOS / "validacao.md").write_text(texto, encoding="utf-8")


def main():
    treino_tudo = pd.read_parquet(config.PASTA_CACHE / "dados_treino.parquet")
    teste_tudo = pd.read_parquet(config.PASTA_CACHE / "dados_teste.parquet")
    resultados = {}
    for tip in config.TIPOLOGIAS:
        treino = treino_tudo[treino_tudo.property_type == tip].reset_index(drop=True)
        teste = teste_tudo[teste_tudo.property_type == tip].reset_index(drop=True)
        log(f"{config.NOME_TIPOLOGIA[tip]}: treino {len(treino):,} | teste {len(teste):,}")
        resultados[tip] = validar_tipologia(tip, treino, teste)
    escrever_relatorio(resultados)
    log("Relatórios: relatorios/validacao.md e relatorios/validacao.csv")


if __name__ == "__main__":
    main()
