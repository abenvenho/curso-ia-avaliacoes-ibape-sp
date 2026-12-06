"""
Motor do classificador didático de padrão construtivo (VEIU 2019 / IUP 2019 — IBAPE/SP).

Porta em Python do motor da versão HTML: mesma rubrica (kb.json), mesmos prompts,
mesma pontuação (mediana ponderada), mesmo auditor. VÁLIDO SOMENTE PARA FINS DIDÁTICOS.
"""
from __future__ import annotations

import base64
import io
import json
import math
import re
import time
import unicodedata
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import requests

KB: Dict[str, Any] = json.loads((Path(__file__).with_name("kb.json")).read_text(encoding="utf-8"))
AVISO: str = KB["aviso"]
CONF_W = {"alta": 1.0, "media": 0.7, "baixa": 0.4}
CF_TXT = {"alta": "alta", "media": "média", "baixa": "baixa"}


# ---------------------------------------------------------------- utilidades
def norm(s: Any) -> str:
    s = "" if s is None else str(s)
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return s.lower().strip()


def clamp(x: float, a: float, b: float) -> float:
    return max(a, min(b, x))


def _num_ok(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def fmt(x: Any, d: int = 3) -> str:
    if not _num_ok(x):
        return "—"
    s = f"{x:,.{d}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pct(x: Any) -> str:
    if not _num_ok(x):
        return "—"
    return f"{int(math.floor(x * 100 + 0.5))}%"


def round_half_up(x: float) -> int:
    return int(math.floor(x + 0.5))


def grupo_key(s: Any) -> Optional[str]:
    if re.search(r"[|<>]", "" if s is None else str(s)):
        return None  # o modelo repetiu o modelo de resposta
    n = re.sub(r"[^a-z]", "", norm(s))
    if not n:
        return None
    mapa = [("barraco", "BARRACO"), ("casa", "CASA"), ("sobrado", "CASA"), ("residencia", "CASA"),
            ("galpao", "GALPAO"), ("cobertura", "COBERTURA"), ("telheiro", "COBERTURA"),
            ("apartamento", "APARTAMENTO"), ("escritorio", "ESCRITORIO"), ("conjunto", "ESCRITORIO"),
            ("sala", "ESCRITORIO"), ("outro", "OUTRO"), ("fora", "OUTRO")]
    for k, v in mapa:
        if n == k or n.startswith(k):
            return v
    return None


def padrao(g: dict, cod: Optional[str]) -> Optional[dict]:
    return next((p for p in g["padroes"] if p["cod"] == cod), None)


def rotulo(g: dict, cod: Optional[str]) -> str:
    p = padrao(g, cod)
    return f"{p['cod']} — {p['nome']}" if p else "—"


def norm_padrao(g: dict, v: Any) -> Optional[str]:
    if v is None:
        return None
    if isinstance(v, dict):
        v = v.get("codigo") or v.get("cod") or v.get("padrao") or v.get("nivel") or ""
    s = str(v).strip().replace(",", ".")
    cods = [p["cod"] for p in g["padroes"]]
    m = re.search(r"\d+(?:\.\d+)+", s)
    if m and m.group(0) in cods:
        return m.group(0)
    n = norm(s)
    if not n or n in ("null", "none") or "nao observ" in n or "indetermin" in n or "nao avali" in n:
        return None
    for p in g["padroes"]:
        if norm(p["nome"]) in n:
            return p["cod"]
    return None


def norm_conf(v: Any) -> str:
    n = norm(v)
    if not n:
        return "media"
    if n.startswith("alt") or n.startswith("high"):
        return "alta"
    if n.startswith("baix") or n.startswith("low"):
        return "baixa"
    m = re.match(r"^[+-]?\d+(?:[.,]\d+)?", n)
    if m:
        x = float(m.group(0).replace(",", "."))
        y = x / 100 if x > 1 else x
        return "alta" if y >= 0.75 else "baixa" if y < 0.45 else "media"
    return "media"


def norm_elevador(v: Any) -> Optional[str]:
    if v is True:
        return "sim"
    if v is False:
        return "nao"
    n = norm(v)
    if n in ("sim", "s", "yes", "com", "com elevador"):
        return "sim"
    if n in ("nao", "n", "no", "sem", "sem elevador"):
        return "nao"
    return None


def norm_id(i: Any) -> str:
    s = re.sub(r"^\[|\]$", "", ("" if i is None else str(i)).strip().upper())
    m = re.match(r"^([A-Z])0*(\d+)", s)
    return m.group(1) + m.group(2) if m else s


# ---------------------------------------------------------------- JSON tolerante
class ErroJSON(ValueError):
    pass


def parse_json_loose(text: Any) -> Any:
    if text is None or text == "":
        raise ErroJSON("Resposta vazia do modelo.")
    t = str(text)
    t = re.sub(r"<think>[\s\S]*?</think>", "", t, flags=re.I)
    if re.search(r"</think>", t, flags=re.I):
        t = re.split(r"</think>", t, flags=re.I)[-1]
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", t, flags=re.I)
    if fence and "{" in fence.group(1):
        t = fence.group(1)
    ini, fim = t.find("{"), t.rfind("}")
    if ini < 0 or fim <= ini:
        raise ErroJSON("Nenhum objeto JSON encontrado na resposta do modelo.")
    core = t[ini:fim + 1]
    a1 = re.sub(r"[“”„]", '"', core)
    a1 = re.sub(r"[‘’]", "'", a1)
    a2 = re.sub(r",\s*([}\]])", r"\1", a1)
    a3 = re.sub(r"^\s*//[^\n]*$", "", a2, flags=re.M)
    a3 = re.sub(r"\bNone\b", "null", a3)
    a3 = re.sub(r"\bTrue\b", "true", a3)
    a3 = re.sub(r"\bFalse\b", "false", a3)
    for c in (core, a1, a2, a3):
        try:
            return json.loads(c)
        except Exception:
            pass
    raise ErroJSON("O modelo respondeu, mas o JSON veio malformado.")


# ---------------------------------------------------------------- prompts
SYS = "\n".join([
    "Você é um engenheiro de avaliações especialista no enquadramento do padrão construtivo de edificações segundo os estudos do IBAPE/SP \"Valores de Edificações de Imóveis Urbanos – VEIU 2019\" (Barraco, Casa, Galpão, Cobertura) e \"Índice de Unidades Padronizadas – IUP 2019\" (Apartamento, Escritório).",
    "Este é um exercício DIDÁTICO.",
    "Regras obrigatórias:",
    "1. O enquadramento considera o CONJUNTO das especificações: arquitetura, distribuição interna, qualidade dos materiais e da execução. Nenhum atributo isolado decide.",
    "2. Padrão construtivo NÃO é estado de conservação. Sujeira, pintura gasta, fissuras ou abandono não rebaixam o padrão; registre-os apenas no estado de conservação.",
    "3. Em construções antigas, considere as características originais da época da construção.",
    "4. Use apenas o que é visível nas fotos ou declarado no texto e nos dados. Se um atributo não puder ser avaliado, use null. Não invente.",
    "5. Responda SOMENTE com um objeto JSON válido, sem texto antes ou depois e sem comentários.",
])


def _vazio(v: Any) -> bool:
    return v is None or str(v).strip() == ""


def input_block(entrada: dict, imagens_enviadas: List[dict]) -> str:
    d = entrada.get("dados") or {}
    linhas: List[str] = []

    def add(rot: str, v: Any, suf: str = "") -> None:
        if not _vazio(v):
            linhas.append(f"- {rot}: {v}{suf}")

    add("Número de pavimentos", d.get("pavimentos"))
    add("Elevador", "sim" if d.get("elevador") == "sim" else "não" if d.get("elevador") == "nao" else "")
    add("Área construída ou privativa", d.get("areaConstruida"), " m²")
    add("Área do terreno", d.get("areaTerreno"), " m²")
    add("Dormitórios", d.get("dormitorios"))
    add("Suítes", d.get("suites"))
    add("Vagas de garagem", d.get("vagas"))
    add("Idade real", d.get("idadeReal"), " anos")
    add("Localização", d.get("local"))
    add("Padrão predominante no entorno", d.get("entorno"))
    out = ["DADOS INFORMADOS PELO USUÁRIO:", "\n".join(linhas) if linhas else "- (nenhum)", "", "DESCRIÇÃO TEXTUAL:"]
    texto = (entrada.get("texto") or "").strip()
    out.append(f'"""\n{texto}\n"""' if texto else "(nenhuma)")
    out.append("")
    if imagens_enviadas:
        out.append(f"FOTOS: {len(imagens_enviadas)} imagem(ns) anexada(s), nesta ordem:")
        out += [f"- {im['label']}" for im in imagens_enviadas]
    elif entrada.get("fotos"):
        out.append("FOTOS: não enviadas (o modelo configurado não aceita imagens). Analise só o texto e os dados.")
    else:
        out.append("FOTOS: nenhuma.")
    return "\n".join(out)


def prompt_tipologia(ib: str) -> str:
    linhas = ["TAREFA: identificar a TIPOLOGIA da edificação principal descrita abaixo.", "Opções:"]
    linhas += [f"- {k}: {v['definicao']} ({v['estudo']} 2019, {v['secao']})" for k, v in KB["grupos"].items()]
    linhas += ["- OUTRO: loja, hotel, hospital, escola, terreno sem edificação ou outra tipologia fora dos estudos.",
               "", ib, "", "Responda neste formato JSON:",
               '{"grupo": "<BARRACO|CASA|GALPAO|COBERTURA|APARTAMENTO|ESCRITORIO|OUTRO>", "confianca": "<alta|media|baixa>", "justificativa": "frase curta", "multiplas_edificacoes": false}']
    return "\n".join(linhas)


def matriz(g: dict) -> str:
    linhas = []
    for a in g["atributos"]:
        linhas.append(f"[{a['id']}] {a['nome']}")
        for p in g["padroes"]:
            desc = a["niveis"].get(p["cod"])
            linhas.append(f"   {p['cod']} {p['nome']}: {desc if desc is not None else '(não especificado no estudo)'}")
    return "\n".join(linhas)


def prompt_extracao(gkey: str, ib: str) -> str:
    g = KB["grupos"][gkey]
    iup = bool(g.get("variantesElevador"))
    ids = [a["id"] for a in g["atributos"]]
    ex = ",\n".join(
        f'    {{"id": "{a["id"]}", "nivel": "<código do padrão ou null>", "evidencia": "<Foto n: ... | Texto: ... | Dados: ...>", "confianca": "<alta|media|baixa>"}}'
        for a in g["atributos"][:2])
    linhas: List[Optional[str]] = [
        f"TAREFA: enquadrar o padrão construtivo de: {g['nome'].upper()} — estudo {g['estudo']} 2019, {g['secao']}.",
        "", "PADRÕES POSSÍVEIS (código — nome):",
        *[f"{p['cod']} — {p['nome']}" for p in g["padroes"]],
        "", "MATRIZ DE ATRIBUTOS (descritores do estudo para cada padrão):", matriz(g),
        "", "REFERÊNCIAS DO ESTUDO:", *["- " + r for r in g["referencias"]],
        "", ib, "", "INSTRUÇÕES:",
        f"- Avalie TODOS os atributos ({', '.join(ids)}). Para cada um, escolha o código do padrão cujo descritor melhor corresponde ao que se observa; use null se não for observável.",
        "- Em \"evidencia\", cite a fonte: \"Foto 2: ...\" ou \"Texto: ...\" ou \"Dados: ...\".",
        "- \"confianca\": \"alta\" (visto com clareza ou declarado), \"media\" (inferência razoável) ou \"baixa\" (indício fraco).",
        "- Informe se o edifício tem elevador: \"sim\", \"nao\" ou null." if iup else None,
        "- Estime o estado de conservação aparente pela letra do Quadro 1 (A a I), SEM deixar que ele influencie o padrão:",
        "  " + "; ".join(f"{e['ref']} {e['nome']}" for e in KB["ec"]),
        "- Dê também o seu juízo global do padrão, considerando o conjunto.",
        "", "FORMATO DA RESPOSTA (somente JSON):", "{", '  "atributos": [', ex + ",",
        f"    ... uma entrada para cada atributo: {', '.join(ids)}", "  ],",
        '  "elevador": "<sim|nao|null>",' if iup else None,
        '  "estado_conservacao": {"ref": "<letra de A a I>", "justificativa": "..."},',
        '  "classificacao_global": {"padrao": "<código do padrão>", "justificativa": "..."},',
        '  "observacoes": "limitações da análise e o que faltou observar"', "}",
    ]
    return "\n".join(x for x in linhas if x is not None)


def prompt_auditor(gkey: str, ib: str, rec: dict) -> str:
    g = KB["grupos"][gkey]
    res = rec["resultado"]
    cods = [p["cod"] for p in g["padroes"]]
    k = cods.index(res["padrao"])
    vizinhos = [g["padroes"][i] for i in (k - 1, k, k + 1) if 0 <= i < len(cods)]
    attr_lines = []
    for a in g["atributos"]:
        e = res["atributos"].get(a["id"])
        if e and e.get("nivel"):
            attr_lines.append(f"- [{a['id']}] {a['nome']} → {rotulo(g, e['nivel'])} ({e['confianca']}): {e.get('evidencia') or 'sem evidência citada'}")
        else:
            attr_lines.append(f"- [{a['id']}] {a['nome']} → não observado")
    desc = [f"[{p['cod']} {p['nome']}]\n" + "\n".join(
        f"   {a['id']}: {a['niveis'].get(p['cod']) if a['niveis'].get(p['cod']) is not None else '(não especificado)'}" for a in g["atributos"])
        for p in vizinhos]
    return "\n".join([
        "TAREFA: você é o AUDITOR. Outro passo da análise enquadrou a edificação abaixo. Seu papel é tentar REFUTAR esse enquadramento:",
        "verifique se as evidências sustentam melhor o padrão imediatamente inferior ou superior, aponte contradições e diga qual informação adicional decidiria a dúvida.",
        "", f"Tipologia: {g['nome']} ({g['estudo']} 2019, {g['secao']})",
        f"Enquadramento proposto (votação ponderada dos atributos): {rotulo(g, res['padrao'])}",
        f"Juízo global do avaliador: {rotulo(g, res['global']) if res.get('global') else 'não informado'}",
        "", "ATRIBUTOS E EVIDÊNCIAS APONTADOS:", *attr_lines,
        "", "DESCRITORES DOS PADRÕES EM DISPUTA:", *desc, "", ib, "",
        "Atenção especial a: (a) confusão entre padrão e estado de conservação; (b) um atributo isolado puxando a classificação; (c) evidência inventada ou não observável nas fotos/texto.",
        "", "Responda somente em JSON:",
        '{"veredito": "<mantem|subir|descer>", "padrao_sugerido": "<código do padrão que você considera correto>", "argumentos": ["..."], "conflitos": ["..."], "risco_confusao_conservacao": false, "informacao_decisiva": "..."}',
    ])


# ---------------------------------------------------------------- pontuação
def normalize_atributos(g: dict, ext: Any) -> Dict[str, dict]:
    out: Dict[str, dict] = {}
    arr = ext.get("atributos") if isinstance(ext, dict) else None
    if isinstance(arr, dict):
        arr = [({"id": k, **v} if isinstance(v, dict) else {"id": k, "nivel": v}) for k, v in arr.items()]
    if not isinstance(arr, list):
        arr = []
    validos = {a["id"] for a in g["atributos"]}

    def primeiro(d: dict, *chaves):
        for c in chaves:
            if d.get(c) is not None:
                return d.get(c)
        return None

    for it in arr:
        if not isinstance(it, dict):
            continue
        i = norm_id(primeiro(it, "id", "atributo", "codigo"))
        if i not in validos:
            continue
        ev = primeiro(it, "evidencia", "evidence")
        out[i] = {"nivel": norm_padrao(g, primeiro(it, "nivel", "padrao", "level")),
                  "evidencia": ("" if ev is None else str(ev))[:400],
                  "confianca": norm_conf(primeiro(it, "confianca", "confidence"))}
    return out


def faixas(p: dict, variante: Optional[str]) -> List[dict]:
    if p.get("pc"):
        return [{"variante": p.get("elevadorFixo"), **p["pc"]}]
    if p.get("variantes"):
        if variante and variante in p["variantes"]:
            return [{"variante": variante, **p["variantes"][variante]}]
        return [{"variante": v, **r} for v, r in p["variantes"].items()]
    return []


def pc_sugerido(r: dict, pos: float) -> dict:
    if r.get("max") is not None:
        return {"valor": r["min"] + pos * (r["max"] - r["min"]), "aberta": False, "soMinimo": False}
    if r.get("med") is not None:
        v = r["med"] if pos >= 0.5 else r["min"] + (pos / 0.5) * (r["med"] - r["min"])
        return {"valor": v, "aberta": True, "soMinimo": False}
    return {"valor": r["min"], "aberta": True, "soMinimo": True}


def prefixo_pc(sug: dict) -> str:
    return "≥ " if sug.get("soMinimo") else "≈ "


def calc_foc(p: dict, ie: Optional[float], ec_ref: Optional[str]) -> Optional[dict]:
    ec = next((e for e in KB["ec"] if e["ref"] == ec_ref), None)
    if not ec or ie is None or not (ie >= 0) or not p or not p.get("ir"):
        return None
    x = min(ie / p["ir"], 1)
    K = (1 - ec["dep"]) * (1 - (x + x * x) / 2)
    return {"ie": ie, "ir": p["ir"], "r": p["r"], "ec": ec["ref"], "ecNome": ec["nome"], "dep": ec["dep"], "x": x, "K": K,
            "foc": p["r"] + K * (1 - p["r"])}


def _num(v: Any) -> Optional[float]:
    if _vazio(v):
        return None
    try:
        x = float(str(v).replace(",", "."))
        return x if math.isfinite(x) else None
    except ValueError:
        return None


def compute_result(gkey: str, ext: Any, dados: Optional[dict] = None) -> dict:
    dados = dados or {}
    ext = ext if isinstance(ext, dict) else {}
    g = KB["grupos"][gkey]
    cods = [p["cod"] for p in g["padroes"]]
    atributos = normalize_atributos(g, ext)
    peso_total = peso_obs = wsum = wk = 0.0
    obs = []
    for a in g["atributos"]:
        peso_total += a["peso"]
        e = atributos.get(a["id"])
        if e and e["nivel"]:
            k = cods.index(e["nivel"])
            w = a["peso"] * CONF_W[e["confianca"]]
            obs.append({"id": a["id"], "k": k, "w": w})
            peso_obs += a["peso"]
            wsum += w
            wk += w * k
    alertas: List[str] = []
    cg = ext.get("classificacao_global")
    glob = norm_padrao(g, (cg.get("padrao") if isinstance(cg, dict) and cg.get("padrao") is not None else cg) if cg is not None else None)
    glob_just = (cg.get("justificativa") or "") if isinstance(cg, dict) else ""
    ecv = ext.get("estado_conservacao")
    ec_raw = (ecv.get("ref") or "") if isinstance(ecv, dict) else ("" if ecv is None else str(ecv))
    ec_modelo = str(ec_raw).strip().upper()[:1] or None
    base = {"grupo": gkey, "atributos": atributos, "global": glob, "globalJust": glob_just,
            "observacoes": ext.get("observacoes") or "",
            "ecModelo": ec_modelo if any(e["ref"] == ec_modelo for e in KB["ec"]) else None,
            "ecJust": (ecv.get("justificativa") or "") if isinstance(ecv, dict) else ""}
    if not obs:
        return {**base, "indeterminado": True, "confianca": "baixa", "cobertura": 0, "dist": [0 for _ in cods],
                "alertas": ["Nenhum atributo pôde ser avaliado com as informações fornecidas."]}

    ordem = sorted(obs, key=lambda o: o["k"])
    mean = wk / wsum
    cum, k_med = 0.0, ordem[-1]["k"]
    for i, o in enumerate(ordem):
        cum += o["w"]
        if cum >= wsum / 2 - 1e-9:
            k_med = o["k"]
            if abs(cum - wsum / 2) < 1e-9 and i + 1 < len(ordem) and ordem[i + 1]["k"] != k_med:
                k_med = round_half_up(mean)
            break
    dist = []
    for i in range(len(cods)):
        acc = 0.0                      # soma simples, na mesma ordem da versão HTML (o sum() do Python compensa arredondamentos)
        for o in obs:
            if o["k"] == i:
                acc += o["w"]
        dist.append(acc / wsum)
    share_k = dist[k_med]
    share_adj = dist[k_med] + (dist[k_med - 1] if k_med - 1 >= 0 else 0) + (dist[k_med + 1] if k_med + 1 < len(dist) else 0)
    cobertura = peso_obs / peso_total
    k_glob = cods.index(glob) if glob else None
    p = g["padroes"][k_med]

    variante = origem_variante = None
    if g.get("variantesElevador"):
        if p.get("elevadorFixo"):
            variante, origem_variante = p["elevadorFixo"], "definição do padrão"
        elif dados.get("elevador") in ("sim", "nao"):
            variante, origem_variante = dados["elevador"], "informado pelo usuário"
        else:
            v = norm_elevador(ext.get("elevador"))
            if v:
                variante, origem_variante = v, "indicado pelo modelo"

    pos = clamp(0.5 + (mean - k_med), 0, 1)
    pos_rot = "terço inferior da faixa" if pos < 0.34 else "terço superior da faixa" if pos > 0.66 else "centro da faixa"
    fx = [{**r, "sugerido": pc_sugerido(r, pos)} for r in faixas(p, variante)]

    confianca = "media"
    if cobertura >= 0.6 and share_k >= 0.5 and share_adj >= 0.85 and (k_glob is None or k_glob == k_med):
        confianca = "alta"
    if cobertura < 0.35 or share_adj < 0.6 or len(obs) < 3 or (k_glob is not None and abs(k_glob - k_med) >= 2):
        confianca = "baixa"

    if g["estudo"] == "IUP":
        alertas.append("Índice do IUP: número puro para o Método Comparativo (proxy ou código ajustado). É vedado o seu uso no Método Evolutivo (IUP, item 3.3.4).")
    if any(r.get("max") is None for r in fx):
        so = "o mínimo e o médio" if p.get("pc") and p["pc"].get("med") is not None else "o mínimo"
        alertas.append(f"Faixa aberta: o estudo publica apenas {so} para {p['cod']} — {p['nome']}.")
    if p.get("variantes") and not variante:
        alertas.append("Não foi possível determinar se há elevador; são mostradas as duas variantes. Informe o elevador nos dados complementares.")
    if p.get("nota"):
        alertas.append(p["nota"])
    if cobertura < 0.5:
        alertas.append(f"Só {pct(cobertura)} do peso dos atributos pôde ser avaliado: resultado frágil. Fotos internas ou uma descrição mais completa ajudariam.")
    if k_glob is not None and k_glob != k_med:
        alertas.append(f"O juízo global do modelo ({rotulo(g, glob)}) difere da votação por atributos ({rotulo(g, p['cod'])}).")
    k_min, k_max = ordem[0]["k"], ordem[-1]["k"]
    if k_max - k_min >= 3:
        alertas.append(f"Os atributos apontam padrões muito distantes (de {rotulo(g, cods[k_min])} a {rotulo(g, cods[k_max])}). Verifique reforma parcial ou edificações de padrões distintos no mesmo imóvel (VEIU, item 3.6.4).")
    if base["ecModelo"] and base["ecModelo"] in "FGHI":
        alertas.append(f"Estado de conservação aparente ruim ({base['ecModelo']}). Confira se o padrão não foi rebaixado por causa da conservação.")

    ec_usado = dados.get("estadoConservacao") or base["ecModelo"]
    ec_origem = "informado pelo usuário" if dados.get("estadoConservacao") else ("indicado pelo modelo" if base["ecModelo"] else None)
    ie = _num(dados.get("idadeAparente"))
    foc = calc_foc(p, ie, ec_usado) if ie is not None else None
    if foc:
        foc["ecOrigem"] = ec_origem
    ireal = _num(dados.get("idadeReal"))
    if ie is not None and ireal is not None and ie > ireal:
        alertas.append("A idade aparente (Ie) não pode superar a idade real (VEIU 3.2.7 / IUP 3.2.6).")

    return {**base, "indeterminado": False, "padrao": p["cod"], "padraoNome": p["nome"], "k": k_med, "media": mean,
            "pos": pos, "posRot": pos_rot, "variante": variante, "origemVariante": origem_variante, "faixas": fx,
            "dist": dist, "shareK": share_k, "shareAdj": share_adj, "cobertura": cobertura, "nObs": len(obs),
            "nAttr": len(g["atributos"]), "confianca": confianca, "alertas": alertas, "foc": foc}


def normalize_auditor(g: dict, a: Any) -> dict:
    a = a if isinstance(a, dict) else {}
    v = norm(a.get("veredito"))
    veredito = ("subir" if (v.startswith("sub") or "acima" in v or "super" in v)
                else "descer" if (v.startswith("desc") or "abaixo" in v or "infer" in v) else "mantem")

    def lista(x):
        if isinstance(x, list):
            return [str(i) for i in x if i]
        return [str(x)] if x else []

    rc = a.get("risco_confusao_conservacao")
    return {"veredito": veredito, "padraoSugerido": norm_padrao(g, a.get("padrao_sugerido")),
            "argumentos": lista(a.get("argumentos")), "conflitos": lista(a.get("conflitos")),
            "riscoConservacao": rc is True or norm(rc) in ("sim", "true"),
            "informacaoDecisiva": str(a["informacao_decisiva"]) if a.get("informacao_decisiva") else ""}


# ---------------------------------------------------------------- imagens
def preparar_imagem(dados: bytes, lado: int = 1024, qualidade: int = 85) -> str:
    """Reduz a imagem (lado maior = `lado` px), converte para JPEG e devolve base64."""
    from PIL import Image, ImageOps
    try:
        import pillow_heif  # fotos HEIC do iPhone
        pillow_heif.register_heif_opener()
    except Exception:
        pass
    im = Image.open(io.BytesIO(dados))
    im = ImageOps.exif_transpose(im)
    if im.mode in ("RGBA", "LA", "P"):
        fundo = Image.new("RGB", im.size, (255, 255, 255))
        im = im.convert("RGBA")
        fundo.paste(im, mask=im.split()[-1])
        im = fundo
    else:
        im = im.convert("RGB")
    im.thumbnail((lado, lado))
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=qualidade)
    return base64.b64encode(buf.getvalue()).decode("ascii")


# ---------------------------------------------------------------- provedores
PROVEDORES: Dict[str, dict] = {
    "manual":     {"nome": "Manual — copiar e colar (ChatGPT, Gemini, Claude…)", "tipo": "manual", "base": "", "chave": False, "json": False, "temp": "", "maxTokens": 0,
                   "dica": "Opcional: anote o chat e o modelo usados (ex.: ChatGPT Plus, Gemini) para aparecer no relatório.", "env": None},
    "openai":     {"nome": "OpenAI", "tipo": "openai", "base": "https://api.openai.com/v1", "chave": True, "json": True, "temp": "", "maxTokens": 8000,
                   "dica": "Modelo com visão, conforme a sua conta. Use 'Listar modelos'.", "env": "OPENAI_API_KEY"},
    "anthropic":  {"nome": "Anthropic (Claude)", "tipo": "anthropic", "base": "https://api.anthropic.com/v1", "chave": True, "json": False, "temp": "", "maxTokens": 4096,
                   "dica": "ex.: claude-sonnet-5-5, claude-haiku-5-5", "env": "ANTHROPIC_API_KEY"},
    "gemini":     {"nome": "Google Gemini", "tipo": "gemini", "base": "https://generativelanguage.googleapis.com/v1beta", "chave": True, "json": True, "temp": "", "maxTokens": 8192,
                   "dica": "Use 'Listar modelos' para ver os disponíveis na sua chave.", "env": "GEMINI_API_KEY"},
    "openrouter": {"nome": "OpenRouter (vários modelos)", "tipo": "openai_compat", "base": "https://openrouter.ai/api/v1", "chave": True, "json": False, "temp": "", "maxTokens": 4096,
                   "dica": "Formato fornecedor/modelo. Use 'Listar modelos'.", "env": "OPENROUTER_API_KEY"},
    "ollama":     {"nome": "Ollama (local)", "tipo": "ollama", "base": "http://localhost:11434", "chave": False, "json": True, "temp": "0.2", "maxTokens": 4096,
                   "dica": "Modelo com visão já baixado (ex.: gemma3, qwen2.5vl, llama3.2-vision).", "env": None},
    "lmstudio":   {"nome": "LM Studio (local)", "tipo": "openai_compat", "base": "http://localhost:1234/v1", "chave": False, "json": False, "temp": "0.2", "maxTokens": 4096,
                   "dica": "Nome do modelo carregado no LM Studio. Use 'Listar modelos'.", "env": None},
    "custom":     {"nome": "Outro compatível com OpenAI", "tipo": "openai_compat", "base": "", "chave": False, "json": False, "temp": "", "maxTokens": 4096,
                   "dica": "vLLM, llama.cpp server, Groq, DeepSeek, servidor da instituição etc.", "env": None},
    # modelos de decisão (respostas tipadas com probabilidades) — ver classificador/decisao.py
    "jev":        {"nome": "Jev — TypeSafe (modelo de decisão)", "tipo": "decisao", "api": "systemone", "imgFmt": "assets", "cabecalhoImagens": True,
                   "base": "https://api.typesafe.ai/v1", "chave": True, "json": False, "temp": "", "maxTokens": 0, "modeloPadrao": "jev-latest",
                   "dica": "jev-latest (ou jev-1.14.0). A chave é criada em console.typesafe.ai, na conta de quem usa.", "env": "TYPESAFE_API_KEY"},
    "clef":       {"nome": "Clef — Cloudflare Workers AI (modelo de decisão)", "tipo": "decisao", "api": "cloudflare", "imgFmt": "images",
                   "base": "https://api.cloudflare.com/client/v4/accounts/{conta}/ai/run/@cf/cloudflare", "chave": True, "json": False, "temp": "", "maxTokens": 0,
                   "modeloPadrao": "clef", "dica": "clef (mais preciso) ou clef-flash (mais rápido). Use um token da Cloudflare com permissão de Workers AI.",
                   "env": "CLOUDFLARE_API_TOKEN", "envConta": "CLOUDFLARE_ACCOUNT_ID"},
    "systemone":  {"nome": "Outro modelo de decisão (API System One)", "tipo": "decisao", "api": "systemone", "imgFmt": "assets", "cabecalhoImagens": False,
                   "base": "http://localhost:30000/v1", "chave": False, "json": False, "temp": "", "maxTokens": 0, "modeloPadrao": "",
                   "dica": "Servidor compatível com a API do Jev, ex.: Clef aberto servido pelo SGLang (http://localhost:30000/v1). Fotos no formato \"assets\" do Jev.",
                   "env": None},
}


def novo_perfil(prov: str, chave: str = "") -> dict:
    d = PROVEDORES[prov]
    return {"id": uuid.uuid4().hex[:8], "nome": d["nome"], "provedor": prov, "tipo": d["tipo"], "base": d["base"],
            "chave": chave, "conta": "", "modelo": d.get("modeloPadrao", ""), "visao": True, "temperatura": d["temp"], "maxTokens": d["maxTokens"],
            "numCtx": 16384, "forcarJson": d["json"]}


class ErroModelo(Exception):
    def __init__(self, msg: str, detalhe: str = ""):
        super().__init__(msg)
        self.detalhe = detalhe


TIMEOUT = (15, 900)   # conexão, leitura (modelos locais podem demorar)


def _base(perfil: dict) -> str:
    return (perfil.get("base") or "").strip().rstrip("/")


def _req(metodo: str, url: str, **kw) -> Any:
    try:
        r = requests.request(metodo, url, timeout=TIMEOUT, **kw)
    except requests.exceptions.ConnectionError as e:
        local = re.search(r"localhost|127\.0\.0\.1|0\.0\.0\.0|192\.168\.|//10\.", url)
        raise ErroModelo("Não foi possível conectar ao servidor local. Confira se ele está rodando e se a URL está certa."
                         if local else "Não foi possível conectar ao provedor (rede ou URL).", str(e)[:400])
    except requests.exceptions.Timeout:
        raise ErroModelo("O servidor demorou demais para responder (tempo esgotado).")
    if not r.ok:
        msg = r.text
        try:
            j = r.json()
            err = j.get("error") if isinstance(j, dict) else None
            errs = j.get("errors") if isinstance(j, dict) else None       # Cloudflare: {"errors": [{"message": ...}]}
            det = j.get("detail") if isinstance(j, dict) else None        # TypeSafe: {"detail": ...}
            msg = ((err.get("message") if isinstance(err, dict) else err) or j.get("message")
                   or (errs[0].get("message") if isinstance(errs, list) and errs and isinstance(errs[0], dict) else None)
                   or (det if isinstance(det, str) else json.dumps(det, ensure_ascii=False) if det else None) or r.text)
        except Exception:
            pass
        dicas = {401: " Verifique a chave de API.", 403: " Acesso negado: chave ou permissão.",
                 404: " Verifique a URL e o nome do modelo.", 429: " Limite de uso ou de créditos atingido."}
        raise ErroModelo(f"Erro HTTP {r.status_code}.{dicas.get(r.status_code, '')}", str(msg)[:800])
    try:
        return r.json()
    except Exception:
        raise ErroModelo("Resposta do servidor não é JSON.", r.text[:800])


def chamar_modelo(perfil: dict, req: dict) -> dict:
    """req = {system, text, images:[{label, mime, b64}]} → {text, ms, tokens, fim}"""
    tipo = perfil["tipo"]
    if tipo == "manual":
        raise ErroModelo("O modo manual não faz chamadas: a resposta é colada pelo usuário.")
    if tipo == "decisao":
        raise ErroModelo("Modelos de decisão não geram texto: use classificador.decisao.")
    base = _base(perfil)
    if not base:
        raise ErroModelo("Informe a URL base do perfil.")
    if not perfil.get("modelo"):
        raise ErroModelo("Informe o nome do modelo no perfil.")
    imgs = (req.get("images") or []) if perfil.get("visao") else []
    t = str(perfil.get("temperatura") or "").strip().replace(",", ".")
    temp = float(t) if t else None
    max_tok = int(perfil.get("maxTokens") or 4096)
    h = {"Content-Type": "application/json"}

    if tipo in ("openai", "openai_compat"):
        url = base + "/chat/completions"
        if perfil.get("chave"):
            h["Authorization"] = "Bearer " + perfil["chave"]
        if perfil.get("provedor") == "openrouter":
            h["X-Title"] = "Classificador didatico de padrao construtivo"
        content: Any = req["text"]
        if imgs:
            content = [{"type": "text", "text": req["text"]}]
            for im in imgs:
                content.append({"type": "text", "text": im["label"]})
                content.append({"type": "image_url", "image_url": {"url": f"data:{im['mime']};base64,{im['b64']}"}})
        body: Dict[str, Any] = {"model": perfil["modelo"], "messages": [{"role": "system", "content": req["system"]}, {"role": "user", "content": content}]}
        body["max_completion_tokens" if tipo == "openai" else "max_tokens"] = max_tok
        if temp is not None:
            body["temperature"] = temp
        if perfil.get("forcarJson"):
            body["response_format"] = {"type": "json_object"}
    elif tipo == "anthropic":
        url = base + "/messages"
        if perfil.get("chave"):
            h["x-api-key"] = perfil["chave"]
        h["anthropic-version"] = "2023-06-01"
        content = []
        for im in imgs:
            content.append({"type": "text", "text": im["label"]})
            content.append({"type": "image", "source": {"type": "base64", "media_type": im["mime"], "data": im["b64"]}})
        content.append({"type": "text", "text": req["text"]})
        body = {"model": perfil["modelo"], "max_tokens": max_tok, "system": req["system"], "messages": [{"role": "user", "content": content}]}
        if temp is not None:
            body["temperature"] = temp
    elif tipo == "gemini":
        modelo = re.sub(r"^models/", "", perfil["modelo"])
        url = f"{base}/models/{requests.utils.quote(modelo, safe='')}:generateContent"
        if perfil.get("chave"):
            h["x-goog-api-key"] = perfil["chave"]
        parts: List[dict] = [{"text": req["text"]}]
        for im in imgs:
            parts.append({"text": im["label"]})
            parts.append({"inline_data": {"mime_type": im["mime"], "data": im["b64"]}})
        body = {"systemInstruction": {"parts": [{"text": req["system"]}]}, "contents": [{"role": "user", "parts": parts}],
                "generationConfig": {"maxOutputTokens": max_tok}}
        if temp is not None:
            body["generationConfig"]["temperature"] = temp
        if perfil.get("forcarJson"):
            body["generationConfig"]["responseMimeType"] = "application/json"
    elif tipo == "ollama":
        url = base + "/api/chat"
        msg: Dict[str, Any] = {"role": "user", "content": req["text"]}
        if imgs:
            msg["images"] = [i["b64"] for i in imgs]
        body = {"model": perfil["modelo"], "stream": False, "messages": [{"role": "system", "content": req["system"]}, msg],
                "options": {"num_ctx": int(perfil.get("numCtx") or 16384), "num_predict": max_tok}}
        if temp is not None:
            body["options"]["temperature"] = temp
        if perfil.get("forcarJson"):
            body["format"] = "json"
    else:
        raise ErroModelo("Tipo de provedor desconhecido: " + str(tipo))

    t0 = time.perf_counter()
    data = _req("POST", url, headers=h, json=body)
    ms = (time.perf_counter() - t0) * 1000
    text, tokens, fim = "", None, None
    if tipo in ("openai", "openai_compat"):
        c = (data.get("choices") or [{}])[0]
        m = c.get("message") or {}
        cont = m.get("content")
        text = "".join(x.get("text", "") for x in cont) if isinstance(cont, list) else (cont or "")
        fim = c.get("finish_reason")
        u = data.get("usage")
        if u:
            tokens = {"entrada": u.get("prompt_tokens"), "saida": u.get("completion_tokens")}
    elif tipo == "anthropic":
        text = "".join(b.get("text", "") for b in data.get("content") or [] if b.get("type") == "text")
        fim = data.get("stop_reason")
        u = data.get("usage")
        if u:
            tokens = {"entrada": u.get("input_tokens"), "saida": u.get("output_tokens")}
    elif tipo == "gemini":
        cands = data.get("candidates") or []
        if not cands and data.get("promptFeedback"):
            raise ErroModelo("O Gemini bloqueou a solicitação.", json.dumps(data["promptFeedback"])[:800])
        c = cands[0] if cands else {}
        text = "".join(p.get("text", "") for p in (c.get("content") or {}).get("parts") or [] if p.get("text") and not p.get("thought"))
        fim = c.get("finishReason")
        u = data.get("usageMetadata")
        if u:
            tokens = {"entrada": u.get("promptTokenCount"), "saida": u.get("candidatesTokenCount")}
    elif tipo == "ollama":
        text = (data.get("message") or {}).get("content") or ""
        fim = data.get("done_reason")
        tokens = {"entrada": data.get("prompt_eval_count"), "saida": data.get("eval_count")}
    if not text and re.search(r"length|max_tokens|MAX_TOKENS", str(fim or "")):
        raise ErroModelo("O modelo esgotou o limite de tokens antes de responder. Aumente \"Máx. tokens\" no perfil.")
    return {"text": text, "ms": ms, "tokens": tokens, "fim": fim}


def listar_modelos(perfil: dict) -> List[str]:
    tipo = perfil["tipo"]
    if tipo == "manual":
        return []
    if tipo == "decisao":
        from . import decisao
        return decisao.listar(perfil)
    base = _base(perfil)
    if not base:
        raise ErroModelo("Informe a URL base.")
    h: Dict[str, str] = {}
    if tipo == "ollama":
        url = base + "/api/tags"
    elif tipo == "gemini":
        url = base + "/models?pageSize=200"
        if perfil.get("chave"):
            h["x-goog-api-key"] = perfil["chave"]
    elif tipo == "anthropic":
        url = base + "/models?limit=100"
        if perfil.get("chave"):
            h["x-api-key"] = perfil["chave"]
        h["anthropic-version"] = "2023-06-01"
    else:
        url = base + "/models"
        if perfil.get("chave"):
            h["Authorization"] = "Bearer " + perfil["chave"]
    data = _req("GET", url, headers=h)
    if tipo == "ollama":
        ids = [m.get("name") or m.get("model") for m in data.get("models") or []]
    elif tipo == "gemini":
        ids = [re.sub(r"^models/", "", m.get("name") or "") for m in data.get("models") or []
               if not m.get("supportedGenerationMethods") or "generateContent" in m["supportedGenerationMethods"]]
    else:
        ids = [m.get("id") or m.get("name") for m in data.get("data") or data.get("models") or []]
    return sorted(i for i in ids if i)


# ---------------------------------------------------------------- execução em etapas
NOMES_ETAPA = {"tipologia": "identificar a tipologia", "extração": "ler os atributos", "auditor": "auditor (tentativa de refutação)"}
CAMPO_ETAPA = {"tipologia": "grupo", "extração": "atributos", "auditor": "veredito"}


def nova_execucao(perfil: dict, entrada: dict, auditor: bool = True) -> dict:
    """Cria o estado de uma classificação. `entrada` = {tipologia, texto, fotos:[{legenda,b64,mime}], dados}."""
    d = PROVEDORES.get(perfil["provedor"], {})
    rec = {
        "id": "r" + uuid.uuid4().hex[:10], "aviso": AVISO, "criadoEm": datetime.now().astimezone().isoformat(timespec="seconds"),
        "perfil": {"nome": perfil["nome"], "provedor": d.get("nome", perfil["provedor"]), "tipo": perfil["tipo"],
                   "modelo": perfil.get("modelo") or ("chat não informado" if perfil["tipo"] == "manual" else ""), "visao": bool(perfil.get("visao"))},
        "entrada": {"tipologia": entrada["tipologia"], "nFotos": len(entrada["fotos"]), "legendas": [f.get("legenda", "") for f in entrada["fotos"]],
                    "texto": entrada.get("texto") or "", "dados": dict(entrada.get("dados") or {})},
        "etapas": [], "alertasExecucao": [], "erro": None, "msTotal": 0.0,
    }
    imagens = [{"label": f"Foto {i + 1}" + (f" — {f['legenda']}" if f.get("legenda") else ""), "mime": f.get("mime", "image/jpeg"), "b64": f["b64"]}
               for i, f in enumerate(entrada["fotos"])]
    if not perfil.get("visao") and imagens:
        rec["alertasExecucao"].append("Perfil marcado como sem visão: as fotos NÃO foram enviadas; a análise usou só texto e dados."
                                      if perfil["tipo"] != "manual" else "Fotos não anexadas ao chat: a análise usou só texto e dados.")
    if not imagens and len((entrada.get("texto") or "").strip()) < 120:
        rec["alertasExecucao"].append("Entrada muito pobre (sem fotos e com descrição curta): o resultado tende a ser pouco confiável.")
    enviadas = imagens if perfil.get("visao") else []
    exe = {"perfil": perfil, "entrada": entrada, "auditor": auditor, "rec": rec, "enviadas": enviadas,
           "ib": input_block(entrada, enviadas), "gkey": None, "fase": "tipologia", "pendente": None}
    if entrada["tipologia"] != "AUTO":
        exe["gkey"] = entrada["tipologia"]
        rec["tipologia"] = {"grupo": entrada["tipologia"], "origem": "usuário"}
        exe["fase"] = "extração"
    return exe


def requisicao_atual(exe: dict) -> dict:
    fase = exe["fase"]
    if fase == "tipologia":
        texto = prompt_tipologia(exe["ib"])
    elif fase == "extração":
        texto = prompt_extracao(exe["gkey"], exe["ib"])
    elif fase == "auditor":
        texto = prompt_auditor(exe["gkey"], exe["ib"], exe["rec"])
    else:
        raise ValueError("execução já concluída")
    return {"etapa": fase, "system": SYS, "text": texto, "images": exe["enviadas"]}


def validar_resposta_manual(etapa: str, texto: str) -> Optional[str]:
    """Devolve uma mensagem de erro, ou None se a resposta colada serve para a etapa."""
    if not (texto or "").strip():
        return "Cole a resposta do chat antes de continuar."
    try:
        j = parse_json_loose(texto)
    except ErroJSON:
        return "Não encontrei um JSON válido. Confira se copiou a resposta inteira (do primeiro { ao último })."
    campo = CAMPO_ETAPA.get(etapa)
    if campo and not (isinstance(j, dict) and campo in j):
        return f'Esta resposta não parece ser desta etapa (falta o campo "{campo}"). Confira se colou a resposta certa.'
    return None


def _aplicar(exe: dict, etapa: str, obj: Any) -> None:
    rec = exe["rec"]
    obj = obj if isinstance(obj, dict) else {}
    if etapa == "tipologia":
        gk = grupo_key(obj.get("grupo"))
        rec["tipologia"] = {"grupo": gk, "origem": "modelo", "confianca": norm_conf(obj.get("confianca")),
                            "justificativa": obj.get("justificativa") or "", "multiplas": bool(obj.get("multiplas_edificacoes"))}
        if not gk:
            raise ErroModelo(f'O modelo indicou uma tipologia não reconhecida: "{obj.get("grupo")}".')
        if gk == "OUTRO":
            rec["foraEscopo"] = True
            exe["fase"] = "fim"
            return
        if rec["tipologia"]["multiplas"]:
            rec["alertasExecucao"].append("O modelo identificou mais de uma edificação: cada uma deve ser enquadrada pelo seu padrão (VEIU 3.6.4).")
        exe["gkey"] = gk
        exe["fase"] = "extração"
    elif etapa == "extração":
        rec["resultado"] = compute_result(exe["gkey"], obj, exe["entrada"].get("dados") or {})
        exe["fase"] = "auditor" if (exe["auditor"] and not rec["resultado"]["indeterminado"]) else "fim"
    elif etapa == "auditor":
        g = KB["grupos"][exe["gkey"]]
        a = normalize_auditor(g, obj)
        cods = [p["cod"] for p in g["padroes"]]
        k_r = cods.index(rec["resultado"]["padrao"])
        k_a = cods.index(a["padraoSugerido"]) if a["padraoSugerido"] else -1
        if k_a >= 0 and k_a != k_r:
            a["veredito"] = "subir" if k_a > k_r else "descer"   # o código sugerido prevalece sobre o rótulo
        elif k_a == k_r:
            a["padraoSugerido"] = None
        if a["veredito"] == "mantem":
            a["padraoSugerido"] = None
        rec["auditor"] = a
        exe["fase"] = "fim"


def _chamar_json(exe: dict, req: dict) -> Any:
    perfil, rec, etapa = exe["perfil"], exe["rec"], req["etapa"]
    if perfil["tipo"] == "decisao":
        from . import decisao
        return decisao.executar_etapa(exe, etapa)
    r = chamar_modelo(perfil, req)
    rec["etapas"].append({"etapa": etapa, "ms": r["ms"], "tokens": r["tokens"], "bruto": (r["text"] or "")[:20000]})
    rec["msTotal"] += r["ms"]
    try:
        return parse_json_loose(r["text"])
    except ErroJSON:
        fix = chamar_modelo(perfil, {"system": SYS, "images": [], "text": "A resposta abaixo deveria ser um único objeto JSON válido, mas não é. Reescreva-a como JSON válido, com o mesmo conteúdo, sem nenhum texto fora do JSON.\n\n" + (r["text"] or "")[:12000]})
        rec["etapas"].append({"etapa": etapa + " (correção do JSON)", "ms": fix["ms"], "tokens": fix["tokens"], "bruto": (fix["text"] or "")[:20000]})
        rec["msTotal"] += fix["ms"]
        try:
            return parse_json_loose(fix["text"])
        except ErroJSON as e2:
            raise ErroModelo(f"{e2} (etapa: {etapa}). Veja a resposta bruta no cartão.")


def avancar(exe: dict, resposta_manual: Optional[str] = None, ao_iniciar_etapa: Optional[Callable[[str], None]] = None) -> str:
    """Executa etapas até terminar ('concluido') ou até precisar de uma resposta colada pelo usuário ('aguardando')."""
    rec = exe["rec"]
    while exe["fase"] != "fim":
        req = requisicao_atual(exe)
        etapa = req["etapa"]
        try:
            if exe["perfil"]["tipo"] == "manual":
                if resposta_manual is None:
                    exe["pendente"] = {"etapa": etapa, "prompt": req["system"] + "\n\n" + req["text"],
                                       "legendas": [im["label"] for im in req["images"]]}
                    return "aguardando"
                texto, resposta_manual = resposta_manual, None
                exe["pendente"] = None
                rec["etapas"].append({"etapa": etapa, "ms": None, "tokens": None, "bruto": texto[:20000]})
                obj = parse_json_loose(texto)
            else:
                if ao_iniciar_etapa:
                    ao_iniciar_etapa(NOMES_ETAPA.get(etapa, etapa))
                obj = _chamar_json(exe, req)
            _aplicar(exe, etapa, obj)
        except (ErroModelo, ErroJSON) as e:
            if etapa == "auditor":
                rec["auditorErro"] = str(e)
                exe["fase"] = "fim"
            else:
                rec["erro"] = str(e)
                rec["erroDetalhe"] = getattr(e, "detalhe", "")
                exe["fase"] = "fim"
        except Exception as e:  # falha inesperada: registra e encerra a execução
            rec["erro"] = f"Falha inesperada: {e}"
            exe["fase"] = "fim"
    exe["pendente"] = None
    return "concluido"


def cancelar(exe: dict) -> None:
    exe["rec"]["erro"] = "Execução cancelada."
    exe["fase"] = "fim"
    exe["pendente"] = None


# ---------------------------------------------------------------- relatório
def relatorio_texto(rec: dict) -> str:
    L: List[str] = []
    barra = "=" * 64
    L += [barra, AVISO, barra, "Classificador didático de padrão construtivo — base VEIU 2019 / IUP 2019 (IBAPE/SP)"]
    try:
        data = datetime.fromisoformat(rec["criadoEm"]).strftime("%d/%m/%Y, %H:%M:%S")
    except Exception:
        data = rec.get("criadoEm", "")
    L.append(f"Data: {data}")
    pf = rec["perfil"]
    L.append(f"Modelo: {pf['nome']} ({pf['provedor']} / {pf['modelo']})" + ("" if pf["visao"] else " — sem visão"))
    L.append(f"Entrada: {rec['entrada']['nFotos']} foto(s); descrição com {len(rec['entrada']['texto'])} caracteres")
    if rec.get("erro"):
        L += ["", "ERRO: " + rec["erro"]]
        if rec.get("erroDetalhe"):
            L.append(rec["erroDetalhe"])
    if rec.get("foraEscopo"):
        L += ["", "Tipologia fora do escopo dos estudos VEIU/IUP: " + ((rec.get("tipologia") or {}).get("justificativa") or "")]
    res = rec.get("resultado")
    if res:
        g = KB["grupos"][res["grupo"]]
        L += ["", f"Tipologia: {g['nome']} — {g['estudo']} 2019, {g['secao']} (origem: {rec['tipologia']['origem']})"]
        if res["indeterminado"]:
            L.append("Padrão: INDETERMINADO — nenhum atributo pôde ser avaliado.")
        else:
            var = (" — com elevador" if res["variante"] == "sim" else " — sem elevador") if res["variante"] else ""
            L.append(f"Padrão (votação ponderada por atributos): {res['padrao']} — {res['padraoNome']}{var}")
            gl = (rotulo(g, res["global"]) + (" (concorda)" if res["global"] == res["padrao"] else " (diverge)")) if res["global"] else "não informado"
            L.append(f"Juízo global do modelo: {gl}")
            for r in res["faixas"]:
                v = " [com elevador]" if r["variante"] == "sim" else " [sem elevador]" if (r["variante"] == "nao" and g.get("variantesElevador")) else ""
                L.append(f"Índice{v}: faixa {fmt(r['min'])} – {fmt(r.get('med'))} – {fmt(r.get('max'))}; sugerido {prefixo_pc(r['sugerido'])}{fmt(r['sugerido']['valor'])}"
                         f"{' (faixa aberta)' if r['sugerido']['aberta'] else ''} ({res['posRot']}; heurística didática)")
            L.append(f"Confiança: {CF_TXT[res['confianca']]} — {res['nObs']}/{res['nAttr']} atributos avaliados ({pct(res['cobertura'])} do peso); "
                     f"{pct(res['shareK'])} dos votos no padrão; {pct(res['shareAdj'])} no padrão ±1")
            a = rec.get("auditor")
            if a:
                ver = "mantém" if a["veredito"] == "mantem" else "sugere SUBIR" if a["veredito"] == "subir" else "sugere DESCER"
                alvo = (" para " + rotulo(g, a["padraoSugerido"])) if a.get("padraoSugerido") and a["padraoSugerido"] != res["padrao"] else ""
                L.append(f"Auditor: {ver}{alvo}")
                L += ["  • " + x for x in a["argumentos"]]
                L += ["  ! " + x for x in a["conflitos"]]
                if a["informacaoDecisiva"]:
                    L.append("  Informação decisiva: " + a["informacaoDecisiva"])
            elif rec.get("auditorErro"):
                L.append("Auditor: falhou — " + rec["auditorErro"])
            L += ["", "Atributos:"]
            for at in g["atributos"]:
                e = res["atributos"].get(at["id"])
                niv = (rotulo(g, e["nivel"]) + " (" + CF_TXT[e["confianca"]] + ")") if e and e["nivel"] else "não observado"
                L.append(f"  [{at['id']}] {at['nome']}: {niv}" + (" — " + e["evidencia"] if e and e.get("evidencia") else ""))
            if res["ecModelo"]:
                nome = next(e["nome"] for e in KB["ec"] if e["ref"] == res["ecModelo"])
                L += ["", f"Estado de conservação aparente (indicativo do modelo): {res['ecModelo']} — {nome}. {res['ecJust']}"]
            if res.get("foc"):
                f = res["foc"]
                L.append(f"Foc = {fmt(f['foc'])} (Ie {f['ie']:g} anos, Ir {f['ir']}, R {pct(f['r'])}, estado {f['ec']} {f['ecOrigem']})")
        al = rec["alertasExecucao"] + (res.get("alertas") or [])
        if al:
            L += ["", "Alertas:"] + ["  - " + x for x in al]
        if res.get("observacoes"):
            L += ["", "Observações do modelo: " + str(res["observacoes"])]
    L += ["", "-" * 64, AVISO + " — não substitui vistoria nem o enquadramento por profissional habilitado."]
    return "\n".join(L)


def json_exportacao(rec: dict) -> str:
    return json.dumps({"aviso": AVISO, "ferramenta": "Classificador didático de padrão construtivo — base VEIU/IUP 2019", **rec},
                      ensure_ascii=False, indent=2, default=str)
