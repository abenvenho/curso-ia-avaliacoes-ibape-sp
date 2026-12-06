"""
Modelos de decisão (Jev / TypeSafe, Clef / Cloudflare e servidores compatíveis com a API "System One").

Em vez de pedir um texto em JSON a um modelo de linguagem, cada etapa vira um conjunto de perguntas
fechadas (sim/não, escolha, escala ordenada) e o modelo devolve probabilidades. As respostas são
convertidas para o MESMO formato que o modelo de linguagem devolveria, de modo que a pontuação
(mediana ponderada), o Pc, o Foc, os alertas e o relatório continuam idênticos.

VÁLIDO SOMENTE PARA FINS DIDÁTICOS.
"""
from __future__ import annotations

import base64
import io
import json
import re
import time
import uuid
from typing import Any, Dict, List, Optional, Tuple

from . import motor as M

KB = M.KB

# limites documentados (nov/2026)
JEV_LADO_MIN, JEV_LADO_MAX, JEV_PIX_MIN, JEV_PIX_MAX = 280, 1568, 78_400, 2_458_624
CLEF_MAX_IMAGENS = 4

REGRA = ("Use só o que é visível nas fotos ou declarado no texto e nos dados. "
         "Padrão construtivo não é estado de conservação: sujeira, pintura gasta ou fissuras não rebaixam o padrão.")


# ---------------------------------------------------------------- utilidades
def _pct(x: float) -> str:
    return f"{round(100 * x)}%"


def _prob_noul(a: Any) -> Optional[float]:
    if isinstance(a, (int, float)):
        return float(a)
    if isinstance(a, dict):
        for c in ("noul", "probability", "probabilidade", "value"):
            v = a.get(c)
            if isinstance(v, (int, float)):
                return float(v)
    return None


def _dist_score(a: Any, n: int) -> Optional[List[float]]:
    """Distribuição sobre os n níveis (posição 0 = nível mais baixo)."""
    if not isinstance(a, dict):
        return None
    pr = a.get("probabilities")
    dist = [0.0] * n
    if isinstance(pr, dict):
        for k, v in pr.items():
            try:
                i = int(str(k).strip())
            except ValueError:
                continue
            if 0 <= i < n and isinstance(v, (int, float)):
                dist[i] = float(v)
    elif isinstance(pr, list):
        for i, v in enumerate(pr[:n]):
            if isinstance(v, (int, float)):
                dist[i] = float(v)
    s = sum(dist)
    if s <= 0:
        sc = a.get("score")
        if isinstance(sc, (int, float)):
            i = int(M.clamp(round(sc), 0, n - 1))
            dist[i] = 1.0
            return dist
        return None
    return [x / s for x in dist]


def _dist_choice(a: Any, opcoes: List[str]) -> Optional[Dict[str, float]]:
    if not isinstance(a, dict):
        return None
    pr = a.get("probabilities")
    if isinstance(pr, dict):
        d = {o: float(pr.get(o) or 0) for o in opcoes}
        s = sum(d.values())
        if s > 0:
            return {o: v / s for o, v in d.items()}
    c = a.get("choice")
    if c in opcoes:
        return {o: (1.0 if o == c else 0.0) for o in opcoes}
    return None


def _conf_atributo(pmax: float) -> str:
    return "alta" if pmax >= 0.6 else "media" if pmax >= 0.4 else "baixa"


def _conf_escolha(p: float) -> str:
    return "alta" if p >= 0.75 else "media" if p >= 0.5 else "baixa"


def _top(g: dict, dist: List[float], n: int = 2) -> str:
    ordem = sorted(range(len(dist)), key=lambda i: -dist[i])[:n]
    return " · ".join(f"{g['padroes'][i]['nome']} {_pct(dist[i])}" for i in ordem if dist[i] > 0.005)


def _qid(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]", "_", s)[:100]


# ---------------------------------------------------------------- imagens
def ajustar_imagem_jev(b64: str) -> Tuple[Optional[str], str]:
    """Devolve (b64 JPEG dentro dos limites do Jev, observação) ou (None, motivo)."""
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")
    except Exception as e:  # pragma: no cover
        return None, f"imagem ilegível ({e})"
    w, h = im.size
    obs = ""
    f = min(1.0, JEV_LADO_MAX / max(w, h), (JEV_PIX_MAX / (w * h)) ** 0.5)
    if f < 1:
        im = im.resize((max(1, int(w * f)), max(1, int(h * f))))
        obs = "reduzida"
    w, h = im.size
    if min(w, h) < JEV_LADO_MIN:
        f = JEV_LADO_MIN / min(w, h)
        if max(w, h) * f <= JEV_LADO_MAX:
            im = im.resize((round(w * f), round(h * f)))
            obs = "ampliada"
        else:  # panorâmica muito estreita: completa com faixas brancas
            fundo = Image.new("RGB", (max(w, JEV_LADO_MIN), max(h, JEV_LADO_MIN)), (255, 255, 255))
            fundo.paste(im, ((fundo.width - w) // 2, (fundo.height - h) // 2))
            im = fundo
            obs = "completada com faixas brancas"
    if im.width * im.height < JEV_PIX_MIN:  # pragma: no cover (já coberto pelo lado mínimo)
        return None, "imagem pequena demais"
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("ascii"), obs


def montar_estado(perfil: dict, ib: str, imagens: List[dict]) -> Tuple[Any, Dict[str, Any], List[str]]:
    """(state, extras do corpo, alertas). Jev: imagens em `assets`; Clef: imagens em `images` (data URL, até 4)."""
    d = M.PROVEDORES[perfil["provedor"]]
    alertas: List[str] = []
    if not imagens:
        return ib, {}, alertas
    if d.get("imgFmt") == "images":
        usadas = imagens[:CLEF_MAX_IMAGENS]
        if len(imagens) > CLEF_MAX_IMAGENS:
            alertas.append(f"O {d['nome']} aceita no máximo {CLEF_MAX_IMAGENS} fotos por chamada: foram usadas só as {CLEF_MAX_IMAGENS} primeiras.")
        return ib, {"images": [f"data:{im.get('mime') or 'image/jpeg'};base64,{im['b64']}" for im in usadas]}, alertas
    state: Dict[str, Any] = {"informacoes": ib}
    assets: Dict[str, Any] = {}
    for i, im in enumerate(imagens, 1):
        b64, obs = ajustar_imagem_jev(im["b64"])
        if not b64:
            alertas.append(f"Foto {i} não enviada ao modelo de decisão: {obs}.")
            continue
        ref = f"img-{uuid.uuid4().hex[:12]}"
        state[f"foto_{i}"] = ref
        assets[ref] = {"type": "image", "format": "jpeg", "data_base64": b64}
    return state, ({"assets": assets} if assets else {}), alertas


# ---------------------------------------------------------------- chamada HTTP
def _url_e_cabecalhos(perfil: dict, com_imagens: bool) -> Tuple[str, Dict[str, str]]:
    d = M.PROVEDORES[perfil["provedor"]]
    base = M._base(perfil)
    if not base:
        raise M.ErroModelo("Informe a URL base do perfil.")
    h = {"Content-Type": "application/json"}
    if perfil.get("chave"):
        h["Authorization"] = "Bearer " + perfil["chave"]
    if d.get("api") == "cloudflare":
        conta = (perfil.get("conta") or "").strip()
        if "{conta}" in base:
            if not conta:
                raise M.ErroModelo("Informe o ID da conta Cloudflare no perfil.")
            base = base.replace("{conta}", conta)
        modelo = (perfil.get("modelo") or "").strip()
        if modelo not in ("clef", "clef-flash"):
            raise M.ErroModelo('No Workers AI, o modelo deve ser "clef" ou "clef-flash".')
        return f"{base}/{modelo}", h
    if com_imagens and d.get("cabecalhoImagens"):
        h["TypeSafe-Danger-Zone-Images"] = "true"
    return base + "/systemone", h


def chamar(perfil: dict, state: Any, questions: Dict[str, dict], extras: Optional[Dict[str, Any]] = None) -> dict:
    """POST no endpoint de decisão. Devolve {answers, ms, tokens, bruto, modelo}."""
    if not perfil.get("modelo"):
        raise M.ErroModelo("Informe o nome do modelo no perfil.")
    extras = extras or {}
    url, h = _url_e_cabecalhos(perfil, bool(extras.get("assets") or extras.get("images")))
    body = {"model": perfil["modelo"].strip(), "state": state, "questions": questions, **extras}
    t0 = time.perf_counter()
    data = M._req("POST", url, headers=h, json=body)
    ms = (time.perf_counter() - t0) * 1000
    if isinstance(data, dict) and "answers" not in data and isinstance(data.get("result"), dict):
        data = data["result"]          # envelope {result, success} da API REST da Cloudflare
    if not isinstance(data, dict) or not isinstance(data.get("answers"), dict):
        raise M.ErroModelo("A resposta não traz o campo \"answers\" esperado de um modelo de decisão.", json.dumps(data, ensure_ascii=False)[:800])
    u = data.get("usage") or {}
    tokens = {"entrada": u.get("input_tokens"), "saida": u.get("output_tokens")} if u else None
    return {"answers": data["answers"], "ms": ms, "tokens": tokens, "modelo": data.get("model"),
            "bruto": json.dumps(data, ensure_ascii=False, indent=1)[:20000]}


def testar(perfil: dict) -> dict:
    r = chamar(perfil, "Teste de conexão do classificador didático.",
               {"teste": {"type": "noul", "instructions": "Este texto é um teste de conexão?"}})
    if _prob_noul(r["answers"].get("teste")) is None:
        raise M.ErroModelo("Conectou, mas a resposta não tem o formato esperado.", r["bruto"][:400])
    return r


def listar(perfil: dict) -> List[str]:
    d = M.PROVEDORES[perfil["provedor"]]
    if d.get("api") == "cloudflare":
        return ["clef", "clef-flash"]
    h = {"Authorization": "Bearer " + perfil["chave"]} if perfil.get("chave") else {}
    data = M._req("GET", M._base(perfil) + "/models", headers=h)
    ids = [m.get("id") or m.get("name") for m in (data.get("data") or data.get("models") or [])] if isinstance(data, dict) else []
    return sorted(i for i in ids if i)


# ---------------------------------------------------------------- perguntas e conversão, por etapa
def perguntas_tipologia() -> Dict[str, dict]:
    crit = {k: f"{v['nome']}: {v['definicao']} ({v['estudo']} 2019, {v['secao']})" for k, v in KB["grupos"].items()}
    crit["OUTRO"] = "Loja, hotel, hospital, escola, terreno sem edificação ou outra tipologia fora dos estudos VEIU/IUP."
    return {
        "grupo": {"type": "choice", "instructions": "Qual é a tipologia da edificação principal descrita nas informações e nas fotos?", "criteria": crit},
        "multiplas": {"type": "noul", "instructions": "Há mais de uma edificação a enquadrar no imóvel (por exemplo, casa e edícula, ou casa e galpão)?"},
    }


def converter_tipologia(ans: dict) -> dict:
    opcoes = list(KB["grupos"]) + ["OUTRO"]
    dist = _dist_choice(ans.get("grupo"), opcoes)
    if not dist:
        raise M.ErroModelo("O modelo de decisão não respondeu à pergunta da tipologia.")
    ordem = sorted(dist, key=lambda o: -dist[o])
    esc = ordem[0]
    nomes = {**{k: v["nome"] for k, v in KB["grupos"].items()}, "OUTRO": "Outra tipologia"}
    pm = _prob_noul(ans.get("multiplas"))
    return {"grupo": esc, "confianca": _conf_escolha(dist[esc]),
            "justificativa": "Modelo de decisão: " + " · ".join(f"{nomes[o]} {_pct(dist[o])}" for o in ordem[:3] if dist[o] > 0.005),
            "multiplas_edificacoes": bool(pm is not None and pm >= 0.5)}


def perguntas_extracao(gkey: str) -> Dict[str, dict]:
    g = KB["grupos"][gkey]
    est = f"{g['estudo']} 2019 ({g['nome']})"
    q: Dict[str, dict] = {}
    for a in g["atributos"]:
        q[_qid("obs_" + a["id"])] = {
            "type": "noul",
            "instructions": f"As fotos, a descrição ou os dados permitem avaliar o atributo \"{a['nome']}\" desta edificação?",
            "criteria": {"true": "Há informação visível ou declarada suficiente sobre esse atributo.",
                         "false": "O atributo não aparece nas fotos nem é descrito; avaliá-lo seria adivinhar."}}
        q[_qid("niv_" + a["id"])] = {
            "type": "score",
            "instructions": f"Pelo {est}, qual descritor corresponde melhor ao atributo \"{a['nome']}\" desta edificação? {REGRA}",
            "criteria": [f"{p['cod']} {p['nome']}: {a['niveis'].get(p['cod']) or '(não especificado no estudo)'}" for p in g["padroes"]]}
    q["global"] = {"type": "score",
                   "instructions": f"Considerando o CONJUNTO (arquitetura, distribuição interna, qualidade dos materiais e da execução), qual o padrão construtivo da edificação pelo {est}? Nenhum atributo isolado decide. {REGRA}",
                   "criteria": [f"{p['cod']} {p['nome']}" for p in g["padroes"]]}
    q["conservacao"] = {"type": "choice",
                        "instructions": f"Qual o estado de conservação aparente da edificação (Quadro 1 do {g['estudo']})? Avalie separadamente do padrão.",
                        "criteria": {e["ref"]: f"{e['nome']}: {e['desc']}" for e in KB["ec"]}}
    if g.get("variantesElevador"):
        q["elevador"] = {"type": "noul", "instructions": "O edifício tem elevador?"}
    return q


def converter_extracao(gkey: str, ans: dict) -> dict:
    g = KB["grupos"][gkey]
    cods = [p["cod"] for p in g["padroes"]]
    n = len(cods)
    atributos, detalhe = [], {}
    for a in g["atributos"]:
        pobs = _prob_noul(ans.get(_qid("obs_" + a["id"])))
        dist = _dist_score(ans.get(_qid("niv_" + a["id"])), n)
        detalhe[a["id"]] = {"pObservavel": pobs, "dist": dist}
        if dist is None or (pobs is not None and pobs < 0.5):
            atributos.append({"id": a["id"], "nivel": None,
                              "evidencia": ("Modelo de decisão: sem resposta para este atributo" if dist is None
                                            else f"Modelo de decisão: não observável (prob. {_pct(pobs)})"),
                              "confianca": "baixa"})
            continue
        i = max(range(n), key=lambda j: dist[j])
        atributos.append({"id": a["id"], "nivel": cods[i], "confianca": _conf_atributo(dist[i]),
                          "evidencia": f"Modelo de decisão: {_top(g, dist)}" + (f" (prob. observável {_pct(pobs)})" if pobs is not None else "")})
    obj: Dict[str, Any] = {"atributos": atributos, "decisao": detalhe,
                           "observacoes": "Leitura por modelo de decisão: respostas tipadas com probabilidades, sem justificativa em texto. "
                                          "Atributos com probabilidade de serem observáveis abaixo de 50% foram tratados como não observados. "
                                          "As probabilidades são a confiança do modelo, não a probabilidade objetiva de o imóvel ser de um padrão."}
    dg = _dist_score(ans.get("global"), n)
    if dg:
        i = max(range(n), key=lambda j: dg[j])
        obj["classificacao_global"] = {"padrao": cods[i], "justificativa": "Modelo de decisão: " + _top(g, dg, 3)}
    refs = [e["ref"] for e in KB["ec"]]
    de = _dist_choice(ans.get("conservacao"), refs)
    if de:
        r = max(de, key=lambda o: de[o])
        obj["estado_conservacao"] = {"ref": r, "justificativa": f"Modelo de decisão: {r} com {_pct(de[r])}."}
    if g.get("variantesElevador"):
        pe = _prob_noul(ans.get("elevador"))
        obj["elevador"] = None if pe is None else "sim" if pe >= 0.7 else "nao" if pe <= 0.3 else None
    return obj


def _vizinhos(gkey: str, rec: dict) -> List[Tuple[str, dict]]:
    g = KB["grupos"][gkey]
    cods = [p["cod"] for p in g["padroes"]]
    k = cods.index(rec["resultado"]["padrao"])
    out = []
    for rot, i in (("descer", k - 1), ("mantem", k), ("subir", k + 1)):
        if 0 <= i < len(cods):
            out.append((rot, g["padroes"][i]))
    return out


def perguntas_auditor(gkey: str, rec: dict) -> Dict[str, dict]:
    g = KB["grupos"][gkey]
    crit = {}
    for rot, p in _vizinhos(gkey, rec):
        desc = "; ".join(f"{a['nome']}: {a['niveis'][p['cod']]}" for a in g["atributos"] if a["niveis"].get(p["cod"]))
        crit[rot] = f"{p['cod']} {p['nome']} — {desc}"
    return {
        "auditor": {"type": "choice",
                    "instructions": f"Releitura independente: qual destes padrões do {g['estudo']} 2019 ({g['nome']}) descreve melhor o CONJUNTO da edificação? {REGRA}",
                    "criteria": crit},
        "conservacao_influencia": {"type": "noul",
                                   "instructions": "O desgaste, a sujeira ou a falta de manutenção visíveis podem estar fazendo a edificação parecer de padrão inferior ao que as suas especificações indicam?"},
    }


def converter_auditor(gkey: str, rec: dict, ans: dict) -> dict:
    g = KB["grupos"][gkey]
    res = rec["resultado"]
    viz = _vizinhos(gkey, rec)
    opcoes = [r for r, _ in viz]
    dist = _dist_choice(ans.get("auditor"), opcoes)
    if not dist:
        raise M.ErroModelo("O modelo de decisão não respondeu à pergunta do auditor.")
    esc = max(dist, key=lambda o: dist[o])
    cod_esc = dict(viz)[esc]["cod"]
    argumentos = ["Releitura independente pelo modelo de decisão, comparando os descritores completos dos padrões vizinhos: "
                  + " · ".join(f"{p['nome']} {_pct(dist[r])}" for r, p in viz) + "."]
    if esc != "mantem" and dist[esc] < 0.5:
        argumentos.append("A preferência pelo padrão vizinho é fraca (abaixo de 50%).")
    cods = [p["cod"] for p in g["padroes"]]
    k = cods.index(res["padrao"])
    conflitos = [f"[{a['id']}] {a['nome']} apontou {M.rotulo(g, e['nivel'])}"
                 for a in g["atributos"] for e in [res["atributos"].get(a["id"])]
                 if e and e.get("nivel") and abs(cods.index(e["nivel"]) - k) >= 2]
    incertos = [a for a in g["atributos"]
                if not (res["atributos"].get(a["id"]) or {}).get("nivel") or (res["atributos"].get(a["id"]) or {}).get("confianca") == "baixa"]
    info = ""
    if incertos:
        a = max(incertos, key=lambda x: x["peso"])
        info = (f"Informação sobre \"{a['nome']}\" (foto ou descrição): é o atributo de maior peso ainda não observado "
                f"ou com leitura incerta (critério automático do classificador).")
    pc = _prob_noul(ans.get("conservacao_influencia"))
    return {"veredito": esc, "padrao_sugerido": cod_esc, "argumentos": argumentos, "conflitos": conflitos,
            "risco_confusao_conservacao": bool(pc is not None and pc >= 0.5), "informacao_decisiva": info}


# ---------------------------------------------------------------- etapa completa
def executar_etapa(exe: dict, etapa: str) -> Any:
    """Faz a chamada da etapa e devolve um objeto no formato que o modelo de linguagem devolveria."""
    perfil, rec = exe["perfil"], exe["rec"]
    state, extras, alertas = montar_estado(perfil, exe["ib"], exe["enviadas"])
    for a in alertas:
        if a not in rec["alertasExecucao"]:
            rec["alertasExecucao"].append(a)
    if etapa == "tipologia":
        q = perguntas_tipologia()
    elif etapa == "extração":
        q = perguntas_extracao(exe["gkey"])
    else:
        q = perguntas_auditor(exe["gkey"], rec)
    r = chamar(perfil, state, q, extras)
    if r.get("modelo"):
        rec["perfil"]["modeloAplicado"] = r["modelo"]
    rec["etapas"].append({"etapa": etapa, "ms": r["ms"], "tokens": r["tokens"], "bruto": r["bruto"]})
    rec["msTotal"] += r["ms"]
    ans = r["answers"]
    if etapa == "tipologia":
        return converter_tipologia(ans)
    if etapa == "extração":
        return converter_extracao(exe["gkey"], ans)
    return converter_auditor(exe["gkey"], rec, ans)
