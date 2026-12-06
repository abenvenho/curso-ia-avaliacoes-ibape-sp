"""
Classificador didático de padrão construtivo — app Streamlit
Base: IBAPE/SP — VEIU 2019 (unidades isoladas) e IUP 2019 (unidades padronizadas).

VÁLIDO SOMENTE PARA FINS DIDÁTICOS. Ferramenta independente; não é publicação do IBAPE/SP.

Para rodar:  streamlit run app.py
"""
from __future__ import annotations

import html
import json
import os
from datetime import datetime

import streamlit as st

from classificador import decisao as D
from classificador import motor as M

LINK_VERSAO_CLAUDE = "https://claude.ai/artifact/KgkrV2U2hH5SCysUtpN1Db"
AVISO = M.AVISO
P = M.PROVEDORES
KB = M.KB
esc = html.escape

st.set_page_config(page_title="Classificador didático de padrão construtivo", page_icon=":material/home_work:", layout="wide")

# ------------------------------------------------------------------ estilo
st.markdown("""
<style>
.aviso-topo{background:#fff4d6;border-bottom:3px solid #b45309;color:#6b2a06;padding:.55rem 1rem;border-radius:6px;margin-bottom:.6rem}
.aviso-topo b{letter-spacing:.06em}
.faixa-res{background:#9b1c1c;color:#fff;text-align:center;font-weight:700;letter-spacing:.08em;padding:.35rem;border-radius:6px;margin-bottom:.6rem;font-size:.9rem}
.rp-cod{font-size:2.1rem;font-weight:700;color:#0e5a66;line-height:1}
.rp-nome{font-size:1.15rem;font-weight:600;margin-top:.2rem}
.rp-sub{color:#5b6573;font-size:.82rem;margin-top:.15rem}
.rpc-val{font-size:1.3rem;font-weight:700}
.conf{display:inline-block;padding:.3rem .7rem;border-radius:999px;font-weight:700;font-size:.85rem}
.conf.alta{background:#e7f5ec;color:#166534}.conf.media{background:#fdf3dc;color:#8a5a00}.conf.baixa{background:#fbe9e9;color:#9b1c1c}
.dist-linha{display:grid;grid-template-columns:160px 1fr 44px;gap:.5rem;align-items:center;font-size:.82rem;margin:.12rem 0}
.dist-barra{height:12px;background:#eef0f2;border-radius:6px;overflow:hidden}
.dist-barra i{display:block;height:100%;background:#9fb5ba}
.dist-linha.esc{font-weight:700}.dist-linha.esc .dist-barra i{background:#0e5a66}
.caixa{border:1px solid #dfe3e8;border-radius:8px;padding:.6rem .8rem;background:#fafbfb;font-size:.9rem;margin:.3rem 0}
.caixa.ok{border-left:4px solid #166534}.caixa.atencao{border-left:4px solid #8a5a00}.caixa.erro{border-left:4px solid #9b1c1c}
.caixa ul{margin:.25rem 0 .1rem;padding-left:1.1rem}
.legenda{font-size:.75rem;color:#5b6573}
.rodape-aviso{color:#9b1c1c;font-weight:700;font-size:.8rem}
.tab-rub{overflow-x:auto}
.tab-rub table{border-collapse:collapse;font-size:.78rem;min-width:900px}
.tab-rub th,.tab-rub td{border-bottom:1px solid #dfe3e8;padding:.35rem .45rem;vertical-align:top;text-align:left}
.tab-rub th{background:#f3f5f7}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ estado
def chave_ambiente(prov: str) -> str:
    """Chave de API vinda de variável de ambiente ou de .streamlit/secrets.toml (opcional)."""
    nome = P[prov].get("env")
    if not nome:
        return ""
    try:
        if nome in st.secrets:
            return str(st.secrets[nome])
    except Exception:
        pass
    return os.environ.get(nome, "")


def conta_ambiente(prov: str) -> str:
    """ID da conta Cloudflare vindo de variável de ambiente ou de .streamlit/secrets.toml (opcional)."""
    nome = P[prov].get("envConta")
    if not nome:
        return ""
    try:
        if nome in st.secrets:
            return str(st.secrets[nome])
    except Exception:
        pass
    return os.environ.get(nome, "")


def perfil_com_ambiente(prov: str) -> dict:
    p = M.novo_perfil(prov, chave_ambiente(prov))
    p["conta"] = conta_ambiente(prov)
    return p


ss = st.session_state
if "perfis" not in ss:
    ss.perfis = [M.novo_perfil("manual")]
    for prov in ("openai", "anthropic", "gemini", "openrouter", "jev", "clef"):   # cria perfis para chaves já configuradas NESTE computador
        if chave_ambiente(prov):
            ss.perfis.append(perfil_com_ambiente(prov))
    ss.usar = {p["id"]: True for p in ss.perfis}
    ss.fila = []          # execuções em andamento (lote atual)
    ss.registros = []     # resultados concluídos
    ss.lote = None
    ss.up_n = 0           # muda a chave do uploader para limpar as fotos
    ss.msg_manual = ""

CAMPOS_DADOS = ["pavimentos", "elevador", "areaConstruida", "areaTerreno", "dormitorios", "suites", "vagas", "idadeReal",
                "local", "entorno", "idadeAparente", "estadoConservacao"]


# ------------------------------------------------------------------ perfis (barra lateral)
def k(campo: str, pid: str) -> str:
    return f"pf_{campo}_{pid}"


def trocar_provedor(p: dict) -> None:
    novo = ss[k("prov", p["id"])]
    antigo = P[p["provedor"]]
    d = P[novo]
    if ss.get(k("nome", p["id"])) == antigo["nome"]:
        ss[k("nome", p["id"])] = d["nome"]
    p.update({"provedor": novo, "tipo": d["tipo"]})
    ss[k("base", p["id"])] = d["base"]
    ss[k("chave", p["id"])] = chave_ambiente(novo)
    ss[k("conta", p["id"])] = conta_ambiente(novo)
    ss[k("modelo", p["id"])] = d.get("modeloPadrao", "")
    ss[k("temp", p["id"])] = d["temp"]
    ss[k("maxtok", p["id"])] = int(d["maxTokens"] or 4096)
    ss[k("json", p["id"])] = d["json"]
    ss.pop(k("lista", p["id"]), None)


def escolher_listado(p: dict) -> None:
    v = ss.get(k("escolha", p["id"]))
    if v and v != "—":
        ss[k("modelo", p["id"])] = v


def editor_perfil(p: dict) -> None:
    pid = p["id"]
    iniciais = {"nome": p["nome"], "prov": p["provedor"], "base": p["base"], "chave": p["chave"], "conta": p.get("conta", ""), "modelo": p["modelo"],
                "visao": p["visao"], "json": p["forcarJson"], "temp": p["temperatura"], "maxtok": int(p["maxTokens"] or 4096),
                "numctx": int(p["numCtx"] or 16384)}
    for c, v in iniciais.items():
        if k(c, pid) not in ss:
            ss[k(c, pid)] = v
    st.text_input("Nome do perfil", key=k("nome", pid))
    st.selectbox("Provedor", list(P), format_func=lambda x: P[x]["nome"], key=k("prov", pid), on_change=trocar_provedor, args=(p,))
    d = P[ss[k("prov", pid)]]
    tipo = d["tipo"]
    if tipo != "manual":
        st.text_input("URL base", key=k("base", pid))
        if d.get("api") == "cloudflare":
            st.text_input("ID da conta Cloudflare", key=k("conta", pid),
                          help="Aparece no painel da Cloudflare (Workers AI). Cada aluno usa o da própria conta.")
        st.text_input("Token da Cloudflare" if d.get("api") == "cloudflare" else "Chave de API", type="password", key=k("chave", pid),
                      help="Fica só na memória desta sessão. Também pode vir de variável de ambiente ou de .streamlit/secrets.toml (veja o README)."
                      + ("" if d["chave"] else " Opcional para servidores locais."))
        ch_amb = chave_ambiente(ss[k("prov", pid)])
        if ch_amb and (ss.get(k("chave", pid)) or "").strip() == ch_amb:
            st.caption(":material/key: Usando a chave configurada **neste computador** (secrets.toml ou variável de ambiente). "
                       "O consumo vai para a conta dona dessa chave.")
    rot_modelo = "Chat usado (opcional, só para o relatório)" if tipo == "manual" else "Modelo"
    st.text_input(rot_modelo, key=k("modelo", pid), help=d["dica"],
                  placeholder="ex.: ChatGPT Plus, Gemini, Claude Pro" if tipo == "manual" else None)
    if tipo != "manual":
        c1, c2 = st.columns(2)
        if c1.button("Listar modelos", key=k("btlist", pid), use_container_width=True):
            sincronizar(p)
            try:
                ss[k("lista", pid)] = M.listar_modelos(p)
                if not ss[k("lista", pid)]:
                    st.warning("Nenhum modelo encontrado.")
            except M.ErroModelo as e:
                st.error(f"{e} {e.detalhe[:200]}")
        if c2.button("Testar conexão", key=k("bttest", pid), use_container_width=True):
            sincronizar(p)
            try:
                if tipo == "decisao":
                    r = D.testar(p)
                    st.success(f"Conectado ({r['ms'] / 1000:.1f} s)" + (f", modelo {r['modelo']}." if r.get("modelo") else "."))
                else:
                    r = M.chamar_modelo({**p, "visao": False}, {"system": "Responda somente com JSON.", "text": 'Responda exatamente com o JSON {"ok": true}', "images": []})
                    try:
                        M.parse_json_loose(r["text"])
                        st.success(f"Conectado ({r['ms'] / 1000:.1f} s).")
                    except M.ErroJSON:
                        st.warning("Conectou, mas a resposta não veio em JSON. Experimente marcar \"Forçar resposta em JSON\".")
            except M.ErroModelo as e:
                st.error(f"{e} {e.detalhe[:200]}")
        lista = ss.get(k("lista", pid))
        if lista:
            st.selectbox(f"{len(lista)} modelo(s) encontrado(s)", ["—"] + lista, key=k("escolha", pid), on_change=escolher_listado, args=(p,))
    with st.expander("Opções avançadas"):
        st.checkbox("Vou anexar as fotos no chat" if tipo == "manual" else "O modelo aceita imagens (visão)", key=k("visao", pid))
        if tipo == "decisao":
            st.caption("Modelos de decisão não geram texto: respondem a perguntas fechadas com probabilidades. "
                       "Por isso não há temperatura nem limite de tokens de resposta.")
        elif tipo != "manual":
            st.checkbox("Forçar resposta em JSON", key=k("json", pid))
            st.text_input("Temperatura (vazio = padrão do provedor)", key=k("temp", pid))
            st.number_input("Máx. tokens de resposta", min_value=256, step=256, key=k("maxtok", pid))
            if tipo == "ollama":
                st.number_input("Contexto (num_ctx, Ollama)", min_value=2048, step=1024, key=k("numctx", pid))
    sincronizar(p)


def sincronizar(p: dict) -> None:
    pid = p["id"]
    if k("nome", pid) not in ss:
        return
    p.update({
        "nome": (ss[k("nome", pid)] or "").strip() or P[ss[k("prov", pid)]]["nome"],
        "provedor": ss[k("prov", pid)], "tipo": P[ss[k("prov", pid)]]["tipo"],
        "base": (ss.get(k("base", pid)) or "").strip(), "chave": (ss.get(k("chave", pid)) or "").strip(),
        "conta": (ss.get(k("conta", pid)) or "").strip(),
        "modelo": (ss.get(k("modelo", pid)) or "").strip(), "visao": bool(ss.get(k("visao", pid))),
        "forcarJson": bool(ss.get(k("json", pid))), "temperatura": (ss.get(k("temp", pid)) or "").strip(),
        "maxTokens": int(ss.get(k("maxtok", pid)) or 4096), "numCtx": int(ss.get(k("numctx", pid)) or 16384),
    })


def novo(prov: str = "openai") -> None:
    p = perfil_com_ambiente(prov)
    ss.perfis.append(p)
    ss.usar[p["id"]] = True
    ss.perfil_edit = p["id"]


def duplicar() -> None:
    a = next(p for p in ss.perfis if p["id"] == ss.perfil_edit)
    sincronizar(a)
    p = {**a, "id": M.uuid.uuid4().hex[:8], "nome": a["nome"] + " (cópia)"}
    ss.perfis.append(p)
    ss.usar[p["id"]] = True
    ss.perfil_edit = p["id"]


def excluir() -> None:
    if len(ss.perfis) <= 1:
        return
    ss.perfis = [p for p in ss.perfis if p["id"] != ss.perfil_edit]
    ss.perfil_edit = ss.perfis[0]["id"]


def importar_perfis() -> None:
    """Callback: troca a lista de perfis pelos do arquivo (roda antes dos widgets, por isso pode mudar 'perfil_edit')."""
    ss.msg_import = ""
    arq = ss.get("up_perfis")
    try:
        dados = json.loads(arq.getvalue().decode("utf-8"))
        novos = [dict(p) for p in dados if isinstance(p, dict) and p.get("provedor") in P]
        if not novos:
            ss.msg_import = "O arquivo não tem perfis reconhecidos."
            return
        for p in novos:
            base = M.novo_perfil(p["provedor"])
            p.update({c: p.get(c, base[c]) for c in base})
            p["id"] = M.uuid.uuid4().hex[:8]
            p["tipo"] = P[p["provedor"]]["tipo"]
            p["chave"] = p.get("chave") or chave_ambiente(p["provedor"])
            p["conta"] = p.get("conta") or conta_ambiente(p["provedor"])
            ss.usar[p["id"]] = True
        ss.perfis = novos
        ss.perfil_edit = novos[0]["id"]
    except Exception as e:
        ss.msg_import = f"Arquivo inválido: {e}"


def rotulo_perfil(p: dict) -> str:
    m = p.get("modelo") or ("chat não informado" if p["tipo"] == "manual" else "modelo não definido")
    return f"{p['nome']} · {m}"


with st.sidebar:
    st.markdown("### 1. Modelos de IA")
    st.caption("Marque os perfis que devem rodar. Com mais de um marcado, o app compara os modelos.")
    for p in ss.perfis:
        ss.usar[p["id"]] = st.checkbox(rotulo_perfil(p), value=ss.usar.get(p["id"], True), key=f"usar_{p['id']}")
    ids = [p["id"] for p in ss.perfis]
    if ss.get("perfil_edit") not in ids:
        ss.perfil_edit = ids[0]
    # sem "key": o rótulo muda quando o perfil é renomeado ou troca de provedor, e um seletor com key voltaria ao 1º perfil
    ss.perfil_edit = st.selectbox("Perfil em edição", ids, index=ids.index(ss.perfil_edit),
                                  format_func=lambda i: next(p["nome"] for p in ss.perfis if p["id"] == i))
    c1, c2 = st.columns(2)
    c1.button("Novo perfil", on_click=novo, use_container_width=True)
    c2.button("Duplicar", on_click=duplicar, use_container_width=True)
    with st.popover("Excluir este perfil", use_container_width=True, disabled=len(ss.perfis) <= 1):
        st.caption("A exclusão não pode ser desfeita.")
        st.button("Confirmar exclusão", on_click=excluir, type="primary", use_container_width=True)
    st.divider()
    editor_perfil(next(p for p in ss.perfis if p["id"] == ss.perfil_edit))
    st.divider()
    with st.expander("Salvar ou carregar perfis"):
        st.download_button("Baixar perfis (sem chaves nem contas)", json.dumps([{**p, "chave": "", "conta": ""} for p in ss.perfis], ensure_ascii=False, indent=2),
                           file_name="perfis_classificador.json", mime="application/json", use_container_width=True)
        arq = st.file_uploader("Carregar perfis (.json)", type=["json"], key="up_perfis")
        if arq is not None:
            st.button("Usar perfis deste arquivo", on_click=importar_perfis, use_container_width=True)
        if ss.get("msg_import"):
            st.error(ss.msg_import)
    st.markdown(f'<div class="rodape-aviso">{AVISO}</div>', unsafe_allow_html=True)


# ------------------------------------------------------------------ cabeçalho
st.markdown(f'<div class="aviso-topo"><b>{AVISO}</b> — demonstração do uso de IA no enquadramento de padrão construtivo. '
            'Não substitui vistoria nem o enquadramento por engenheiro ou arquiteto habilitado.</div>', unsafe_allow_html=True)
st.title("Classificador didático de padrão construtivo")
st.caption("Base: IBAPE/SP — Valores de Edificações de Imóveis Urbanos (VEIU 2019) e Índice de Unidades Padronizadas (IUP 2019). "
           f"Rubrica {KB['versao']}. Ferramenta didática independente; não é publicação do IBAPE/SP.")

aba_class, aba_rub, aba_guia = st.tabs(["Classificar", "Rubrica", "Guia e método"])


# ------------------------------------------------------------------ utilidades de entrada
@st.cache_data(show_spinner=False, max_entries=200)
def reduzir(dados: bytes, lado: int) -> str:
    return M.preparar_imagem(dados, lado)


EXEMPLO_TEXTO = ("Sobrado geminado de um lado, em rua residencial com casas de padrão semelhante. Térreo com sala para dois ambientes, lavabo, "
                 "cozinha, área de serviço e dependência de empregada; no pavimento superior, três dormitórios, sendo uma suíte, e banheiro social. "
                 "Garagem coberta para dois carros. Pisos em cerâmica esmaltada no térreo e laminado nos dormitórios; paredes com massa corrida e "
                 "pintura látex; banheiros com azulejo até o teto e louças e metais de padrão comercial; aquecedor a gás individual. Fachada com "
                 "pintura texturizada e aplicação de pedra na entrada. Caixilhos de alumínio de linha comercial. Telhado com telhas cerâmicas e "
                 "forro de gesso. Construção com cerca de 20 anos; pintura externa desgastada e algumas fissuras superficiais no muro.")
EXEMPLO_DADOS = {"pavimentos": "2", "elevador": "", "areaConstruida": "185", "areaTerreno": "250", "dormitorios": "3", "suites": "1",
                 "vagas": "2", "idadeReal": "20", "local": "São Paulo/SP", "entorno": "casas de padrão médio", "idadeAparente": "15",
                 "estadoConservacao": ""}


def carregar_exemplo() -> None:
    ss.in_tipologia = "AUTO"
    ss.in_texto = EXEMPLO_TEXTO
    for c, v in EXEMPLO_DADOS.items():
        ss["d_" + c] = v


def limpar_imovel() -> None:
    ss.in_tipologia = "AUTO"
    ss.in_texto = ""
    for c in CAMPOS_DADOS:
        ss["d_" + c] = ""
    ss.up_n += 1


TIPOLOGIAS = {"AUTO": "Detectar automaticamente", "BARRACO": "Barraco (VEIU)", "CASA": "Casa (VEIU)", "GALPAO": "Galpão (VEIU)",
              "COBERTURA": "Cobertura / telheiro (VEIU)", "APARTAMENTO": "Apartamento (IUP)", "ESCRITORIO": "Escritório (IUP)"}


# ------------------------------------------------------------------ execução
def perfis_marcados() -> list:
    return [p for p in ss.perfis if ss.usar.get(p["id"])]


def processar_fila(resposta_manual: str | None = None) -> None:
    """Avança as execuções do lote; para quando uma etapa manual precisa da resposta do usuário."""
    while ss.fila:
        exe = ss.fila[0]
        rot = exe["rec"]["perfil"]["nome"] + (f" ({exe['perfil']['modelo']})" if exe["perfil"].get("modelo") else "")
        if exe["perfil"]["tipo"] == "manual":
            estado = M.avancar(exe, resposta_manual=resposta_manual)
            resposta_manual = None
        else:
            with st.status(f"{rot}: iniciando…", expanded=False) as stt:
                estado = M.avancar(exe, ao_iniciar_etapa=lambda et: stt.update(label=f"{rot}: {et}…"))
                stt.update(label=f"{rot}: {'erro' if exe['rec'].get('erro') else 'concluído'}",
                           state="error" if exe["rec"].get("erro") else "complete")
        if estado == "aguardando":
            return
        rec = exe["rec"]
        rec["lote"] = ss.lote
        ss.registros.append(rec)
        ss.fila.pop(0)


def iniciar_classificacao(fotos_up: list, legendas: dict) -> bool:
    sel = perfis_marcados()
    for p in sel:
        sincronizar(p)
    erros = []
    if not sel:
        erros.append("Marque ao menos um perfil de modelo na barra lateral.")
    for p in sel:
        if p["tipo"] != "manual" and (not p.get("modelo") or not p.get("base")):
            erros.append(f'Complete o perfil "{p["nome"]}": URL base e modelo.')
        if P[p["provedor"]]["chave"] and not p.get("chave"):
            erros.append(f'Informe a chave de API do perfil "{p["nome"]}".')
    if not fotos_up and not (ss.get("in_texto") or "").strip():
        erros.append("Envie fotos, uma descrição ou ambos.")
    if erros:
        for e in erros:
            st.error(e)
        return False
    lado = int(ss.get("in_resolucao", 1024))
    fotos = []
    for f in fotos_up:
        try:
            fotos.append({"legenda": (legendas.get(f.file_id) or "").strip(), "b64": reduzir(f.getvalue(), lado), "mime": "image/jpeg"})
        except Exception:
            st.error(f'Não foi possível ler "{f.name}". Converta para JPG ou PNG.')
            return False
    entrada = {"tipologia": ss.get("in_tipologia", "AUTO"), "texto": ss.get("in_texto", ""), "fotos": fotos,
               "dados": {c: ss.get("d_" + c, "") for c in CAMPOS_DADOS}}
    ss.lote = M.uuid.uuid4().hex[:8]
    ss.fila = [M.nova_execucao(dict(p), entrada, auditor=bool(ss.get("op_auditor", True))) for p in sel]
    processar_fila()
    return True


# ------------------------------------------------------------------ renderização de resultados
CONF_ROT = {"alta": "Confiança alta", "media": "Confiança média", "baixa": "Confiança baixa"}


def var_rot(v, g) -> str:
    if not g.get("variantesElevador"):
        return ""
    return "com elevador" if v == "sim" else "sem elevador" if v == "nao" else ""


def resumo_pc(res: dict, g: dict) -> str:
    if not res or res.get("indeterminado"):
        return "—"
    partes = []
    for r in res["faixas"]:
        s = M.prefixo_pc(r["sugerido"]) + M.fmt(r["sugerido"]["valor"])
        if len(res["faixas"]) > 1:
            s += f" ({var_rot(r['variante'], g)})"
        partes.append(s)
    return " / ".join(partes)


def relatorio_html(rec: dict) -> str:
    return f"""<!DOCTYPE html><html lang="pt-BR"><head><meta charset="utf-8"><title>{esc(AVISO)} — classificação</title>
<style>body{{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;margin:2rem;color:#1c2430}}
.f{{background:#9b1c1c;color:#fff;text-align:center;font-weight:700;letter-spacing:.08em;padding:.5rem;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
pre{{white-space:pre-wrap;font-size:12px;line-height:1.45}}</style></head><body>
<div class="f">{esc(AVISO)}</div><pre>{esc(M.relatorio_texto(rec))}</pre><div class="f">{esc(AVISO)}</div></body></html>"""


def cartao(rec: dict) -> None:
    res = rec.get("resultado")
    tip = rec.get("tipologia") or {}
    g = KB["grupos"].get(res["grupo"]) if res else KB["grupos"].get(tip.get("grupo") or "")
    with st.container(border=True):
        st.markdown(f'<div class="faixa-res">{AVISO}</div>', unsafe_allow_html=True)
        pf = rec["perfil"]
        tok_e = sum((e.get("tokens") or {}).get("entrada") or 0 for e in rec["etapas"])
        tok_s = sum((e.get("tokens") or {}).get("saida") or 0 for e in rec["etapas"])
        tempo = "respostas coladas manualmente" if pf["tipo"] == "manual" else f"{rec['msTotal'] / 1000:.1f} s"
        meta = [f"**{pf['nome']}**" + (f" · {pf['provedor']}" if pf["nome"] != pf["provedor"] else "") + f" · {pf['modelo']}" + ("" if pf["visao"] else " (sem fotos)"),
                datetime.fromisoformat(rec["criadoEm"]).strftime("%d/%m/%Y %H:%M"), tempo, f"{rec['entrada']['nFotos']} foto(s)"]
        if tok_e or tok_s:
            meta.append(f"{tok_e:,} tokens de entrada · {tok_s:,} de saída".replace(",", "."))
        st.caption(" · ".join(meta))

        if rec.get("erro"):
            st.error(rec["erro"])
            if rec.get("erroDetalhe"):
                st.code(rec["erroDetalhe"], language=None, wrap_lines=True)
        elif rec.get("foraEscopo"):
            st.warning("Tipologia fora do escopo do VEIU/IUP. " + (tip.get("justificativa") or "") +
                       " Lojas e outras tipologias devem ser avaliadas preferencialmente pelo método comparativo (VEIU 3.6.3). "
                       "Defina a tipologia manualmente se discordar.")
        elif res and res["indeterminado"]:
            st.warning(f"{g['nome']}: padrão indeterminado — nenhum atributo pôde ser avaliado com a entrada fornecida.")
        elif res:
            p = M.padrao(g, res["padrao"])
            vr = var_rot(res["variante"], g)
            c1, c2, c3 = st.columns([1.3, 1.1, 0.8])
            orig = "identificada pelo modelo" if tip.get("origem") == "modelo" else "definida pelo usuário"
            c1.markdown(f'<div class="rp-cod">{esc(p["cod"])}</div><div class="rp-nome">{esc(g["nome"])} — Padrão {esc(p["nome"])}{(" " + vr) if vr else ""}</div>'
                        f'<div class="rp-sub">{g["estudo"]} 2019 · {esc(g["secao"])} · tipologia {orig}'
                        f'{(" · elevador: " + esc(res["origemVariante"])) if res["variante"] else ""}</div>', unsafe_allow_html=True)
            linhas = [f'<div class="legenda">Índice Pc sugerido ({esc(res["posRot"])}; heurística didática)</div>']
            for r in res["faixas"]:
                linhas.append(f'<div><span class="rpc-val">{M.prefixo_pc(r["sugerido"])}{M.fmt(r["sugerido"]["valor"])}</span>'
                              f'{" <b>" + var_rot(r["variante"], g) + "</b>" if len(res["faixas"]) > 1 else ""}'
                              f'{" <span class=legenda>(faixa aberta)</span>" if r["sugerido"]["aberta"] else ""}<br>'
                              f'<span class="legenda">faixa {M.fmt(r["min"])} · {M.fmt(r.get("med"))} · {M.fmt(r.get("max"))} (mín · médio · máx)</span></div>')
            c2.markdown("".join(linhas), unsafe_allow_html=True)
            c3.markdown(f'<span class="conf {res["confianca"]}">{CONF_ROT[res["confianca"]]}</span><div class="legenda" style="margin-top:.4rem">'
                        f'{res["nObs"]}/{res["nAttr"]} atributos avaliados<br>{M.pct(res["cobertura"])} do peso · {M.pct(res["shareK"])} dos votos no padrão</div>',
                        unsafe_allow_html=True)

            k_glob = next((i for i, pp in enumerate(g["padroes"]) if pp["cod"] == res["global"]), -1)
            barras = "".join(
                f'<div class="dist-linha{" esc" if i == res["k"] else ""}"><span>{esc(pp["cod"])} {esc(pp["nome"])}{" ◆" if i == k_glob else ""}</span>'
                f'<div class="dist-barra"><i style="width:{res["dist"][i] * 100:.1f}%"></i></div><span>{M.pct(res["dist"][i])}</span></div>'
                for i, pp in enumerate(g["padroes"]))
            st.markdown(f"**Votos ponderados por padrão**{barras}<div class='legenda'>Barra escura = padrão escolhido pela mediana ponderada. ◆ = juízo global do modelo.</div>",
                        unsafe_allow_html=True)

            if res["global"]:
                conc = "concorda com a votação" if res["global"] == res["padrao"] else "diverge da votação"
                st.markdown(f'<div class="caixa"><b>Juízo global do modelo:</b> {esc(M.rotulo(g, res["global"]))} — <b>{conc}</b>'
                            f'{(". " + esc(res["globalJust"])) if res["globalJust"] else ""}</div>', unsafe_allow_html=True)
            if tip.get("origem") == "modelo" and tip.get("justificativa"):
                st.markdown(f'<div class="caixa"><b>Tipologia:</b> {esc(g["nome"])} (confiança {M.CF_TXT.get(tip.get("confianca"), "")}): {esc(tip["justificativa"])}</div>',
                            unsafe_allow_html=True)
            a = rec.get("auditor")
            if a:
                ver = {"mantem": "Mantém o enquadramento", "subir": "Sugere SUBIR", "descer": "Sugere DESCER"}[a["veredito"]]
                alvo = (" para " + esc(M.rotulo(g, a["padraoSugerido"]))) if a.get("padraoSugerido") and a["padraoSugerido"] != res["padrao"] else ""
                partes = [f'<div class="caixa {"ok" if a["veredito"] == "mantem" else "atencao"}"><b>Auditor (tentativa de refutação): {ver}{alvo}</b>']
                if a["argumentos"]:
                    partes.append("<ul>" + "".join(f"<li>{esc(x)}</li>" for x in a["argumentos"]) + "</ul>")
                if a["conflitos"]:
                    partes.append("<b>Conflitos:</b><ul>" + "".join(f"<li>{esc(x)}</li>" for x in a["conflitos"]) + "</ul>")
                if a["riscoConservacao"]:
                    partes.append("<div><b>Atenção:</b> risco de confusão entre padrão e estado de conservação.</div>")
                if a["informacaoDecisiva"]:
                    partes.append(f"<div><b>Informação que decidiria:</b> {esc(a['informacaoDecisiva'])}</div>")
                partes.append('<div class="legenda">O auditor não altera o resultado; a decisão é do avaliador.</div></div>')
                st.markdown("".join(partes), unsafe_allow_html=True)
            elif rec.get("auditorErro"):
                st.markdown(f'<div class="caixa erro"><b>Auditor falhou:</b> {esc(rec["auditorErro"])}</div>', unsafe_allow_html=True)

        alertas = rec["alertasExecucao"] + ((res or {}).get("alertas") or [])
        if alertas:
            st.markdown('<div class="caixa atencao"><b>Alertas</b><ul>' + "".join(f"<li>{esc(x)}</li>" for x in alertas) + "</ul></div>",
                        unsafe_allow_html=True)

        if res and not res["indeterminado"]:
            with st.expander("Atributos e evidências", expanded=True):
                linhas = []
                for at in g["atributos"]:
                    e = res["atributos"].get(at["id"])
                    ok = bool(e and e["nivel"])
                    linhas.append({"Atributo": f"{at['id']} — {at['nome']}", "Peso": at["peso"],
                                   "Padrão apontado": M.rotulo(g, e["nivel"]) if ok else "não observado",
                                   "Confiança": M.CF_TXT[e["confianca"]] if ok else "", "Evidência": (e or {}).get("evidencia", "")})
                st.dataframe(linhas, hide_index=True, use_container_width=True, height=35 * (len(linhas) + 1) + 3,
                             column_config={"Evidência": st.column_config.TextColumn(width="large"), "Peso": st.column_config.NumberColumn(width="small")})
            ec = next((x for x in KB["ec"] if x["ref"] == res["ecModelo"]), None) if res["ecModelo"] else None
            if ec or res.get("foc"):
                t = []
                if ec:
                    t.append(f"Indicação do modelo (só indicativa; depende de vistoria): <b>{ec['ref']} — {esc(ec['nome'])}</b>{('. ' + esc(res['ecJust'])) if res['ecJust'] else ''}")
                f = res.get("foc")
                if f:
                    t.append(f"Foc = R + K × (1 − R) = <b>{M.fmt(f['foc'])}</b> — Ie {f['ie']:g} anos; Ir {f['ir']} anos; Ie/Ir {M.pct(f['x'])}; R {M.pct(f['r'])}; "
                             f"estado {f['ec']} ({M.fmt(f['dep'] * 100, 2)}%, {esc(f['ecOrigem'] or '')}); K {M.fmt(f['K'], 4)}.")
                else:
                    t.append("<span class='legenda'>Informe a idade aparente nos dados complementares para calcular o Foc.</span>")
                st.markdown('<div class="caixa"><b>Estado de conservação e Foc</b><br>' + "<br>".join(t) + "</div>", unsafe_allow_html=True)
            if res.get("observacoes"):
                st.markdown(f'<div class="caixa"><b>Observações do modelo:</b> {esc(str(res["observacoes"]))}</div>', unsafe_allow_html=True)

        if rec["etapas"]:
            with st.expander(f"Respostas brutas do modelo ({len(rec['etapas'])})"):
                for e in rec["etapas"]:
                    info = f" — {e['ms'] / 1000:.1f} s" if e.get("ms") else ""
                    if e.get("tokens"):
                        info += f" · {e['tokens'].get('entrada')} / {e['tokens'].get('saida')} tokens"
                    st.markdown(f"**{e['etapa']}**{info}")
                    st.code(e["bruto"] or "(vazio)", language=None, wrap_lines=True)

        nome_base = f"classificacao_{(res or {}).get('grupo', 'erro').lower()}_{(res or {}).get('padrao', '')}_{rec['id']}"
        d1, d2, d3, d4 = st.columns([1, 1, 1, 2.2])
        d1.download_button("Relatório (.txt)", M.relatorio_texto(rec), file_name=nome_base + ".txt", mime="text/plain", key="dt_" + rec["id"], use_container_width=True)
        d2.download_button("Relatório (HTML)", relatorio_html(rec), file_name=nome_base + ".html", mime="text/html", key="dh_" + rec["id"], use_container_width=True,
                           help="Abra no navegador e imprima ou salve em PDF.")
        d3.download_button("Dados (.json)", M.json_exportacao(rec), file_name=nome_base + ".json", mime="application/json", key="dj_" + rec["id"], use_container_width=True)
        d4.markdown(f'<div class="rodape-aviso" style="padding-top:.5rem">{AVISO} — não substitui vistoria nem o enquadramento por profissional habilitado.</div>',
                    unsafe_allow_html=True)


def comparacao(recs: list) -> None:
    linhas = []
    for r in recs:
        res = r.get("resultado")
        g = KB["grupos"][res["grupo"]] if res else None
        if r.get("erro"):
            pad = "erro"
        elif r.get("foraEscopo"):
            pad = "fora do escopo"
        elif not res or res["indeterminado"]:
            pad = "indeterminado"
        else:
            pad = f"{res['padrao']} {res['padraoNome']} {var_rot(res['variante'], g)}".strip()
        a = r.get("auditor")
        aud = ({"mantem": "mantém", "subir": "subir", "descer": "descer"}[a["veredito"]] + (f" → {a['padraoSugerido']}" if a.get("padraoSugerido") else "")) if a else ("falhou" if r.get("auditorErro") else "—")
        linhas.append({"Perfil": r["perfil"]["nome"], "Modelo": r["perfil"]["modelo"], "Tipologia": g["nome"] if g else ("—" if not r.get("foraEscopo") else "fora do escopo"),
                       "Padrão (votação)": pad, "Juízo global": M.rotulo(g, res["global"]) if res and res.get("global") else "—",
                       "Índice sugerido": resumo_pc(res, g) if g else "—",
                       "Confiança": M.CF_TXT[res["confianca"]] if res and not res["indeterminado"] else "—", "Auditor": aud})
    validos = [f"{r['resultado']['grupo']}:{r['resultado']['padrao']}" for r in recs if r.get("resultado") and not r["resultado"]["indeterminado"]]
    with st.container(border=True):
        st.markdown(f'<div class="faixa-res">{AVISO}</div>', unsafe_allow_html=True)
        st.markdown("**Comparação entre modelos (última execução)**")
        if len(validos) >= 2:
            st.caption("Os modelos concordaram no padrão." if len(set(validos)) == 1
                       else "Os modelos divergiram: bom ponto de discussão — compare as evidências de cada um nos cartões abaixo.")
        st.dataframe(linhas, hide_index=True, use_container_width=True)


# ------------------------------------------------------------------ aba Classificar
with aba_class:
    col_in, col_run = st.columns([1.35, 1], gap="large")
    with col_in:
        st.markdown("### 2. Imóvel")
        st.selectbox("Tipologia", list(TIPOLOGIAS), format_func=lambda x: TIPOLOGIAS[x], key="in_tipologia")
        fotos_up = st.file_uploader("Fotos (fachada, áreas comuns, interiores, banheiro, cozinha…)", type=["jpg", "jpeg", "png", "webp", "heic", "heif"],
                                    accept_multiple_files=True, key=f"up_fotos_{ss.up_n}") or []
        legendas = {}
        if fotos_up:
            if len(fotos_up) > 10:
                st.warning("Muitas fotos aumentam o custo e podem exceder o contexto de modelos locais. Prefira até 6–8 fotos representativas.")
            cols = st.columns(4)
            for i, f in enumerate(fotos_up):
                with cols[i % 4]:
                    try:
                        import base64
                        st.image(base64.b64decode(reduzir(f.getvalue(), 360)), use_container_width=True)
                    except Exception:
                        st.error(f"Não foi possível ler {f.name}.")
                    legendas[f.file_id] = st.text_input(f"Foto {i + 1} — legenda", key=f"leg_{f.file_id}", placeholder="ex.: Fachada, Banheiro")
        st.selectbox("Lado maior enviado ao modelo", [768, 1024, 1536], index=1, key="in_resolucao",
                     format_func=lambda x: {768: "768 px (mais rápido)", 1024: "1024 px", 1536: "1536 px (mais detalhe)"}[x])
        st.text_area("Descrição textual", key="in_texto", height=170,
                     placeholder="Ex.: anúncio, memorial descritivo ou anotações de vistoria — arquitetura, pavimentos, programa, acabamentos, instalações, áreas comuns…")
        with st.expander("Dados complementares (opcionais)"):
            a, b, c = st.columns(3)
            a.text_input("Nº de pavimentos", key="d_pavimentos")
            b.selectbox("Elevador", ["", "sim", "nao"], format_func=lambda x: {"": "não informado", "sim": "sim", "nao": "não"}[x], key="d_elevador")
            c.text_input("Área construída / privativa (m²)", key="d_areaConstruida")
            a.text_input("Área do terreno (m²)", key="d_areaTerreno")
            b.text_input("Dormitórios", key="d_dormitorios")
            c.text_input("Suítes", key="d_suites")
            a.text_input("Vagas", key="d_vagas")
            b.text_input("Idade real (anos)", key="d_idadeReal")
            c.text_input("Localização (bairro, cidade)", key="d_local")
            st.text_input("Padrão predominante no entorno", key="d_entorno", placeholder="ex.: casas de padrão médio")
            st.caption("Para calcular o Foc (Ross-Heidecke), informe a idade aparente. O estado de conservação, se não informado, é o indicado pelo modelo.")
            a2, b2 = st.columns(2)
            a2.text_input("Idade aparente — Ie (anos)", key="d_idadeAparente")
            b2.selectbox("Estado de conservação", [""] + [e["ref"] for e in KB["ec"]], key="d_estadoConservacao",
                         format_func=lambda x: "usar indicação do modelo" if not x else f"{x} — {next(e['nome'] for e in KB['ec'] if e['ref'] == x)}")
        b1, b2 = st.columns(2)
        b1.button("Carregar exemplo", on_click=carregar_exemplo, use_container_width=True)
        b2.button("Limpar imóvel", on_click=limpar_imovel, use_container_width=True)

    with col_run:
        st.markdown("### 3. Classificar")
        sel = perfis_marcados()
        st.caption("Perfis que vão rodar: " + (", ".join(p["nome"] for p in sel) if sel else "nenhum — marque na barra lateral."))
        st.checkbox("Rodar o auditor (2ª leitura que tenta refutar o resultado)", value=True, key="op_auditor")
        st.caption("Cada perfil faz até 3 chamadas: tipologia (se automática), atributos e auditor. Modelos locais podem levar alguns minutos.")
        if st.button("Classificar", type="primary", use_container_width=True, disabled=bool(ss.fila)):
            if iniciar_classificacao(fotos_up, legendas):
                st.rerun()

        if ss.fila and ss.fila[0].get("pendente"):
            st.info("Etapa manual aguardando a resposta do chat: veja o painel logo abaixo.")

    # ---- etapa manual pendente (largura total)
    if ss.fila and ss.fila[0].get("pendente"):
        exe = ss.fila[0]
        pend = exe["pendente"]
        total = (1 if exe["entrada"]["tipologia"] == "AUTO" else 0) + 1 + (1 if exe["auditor"] else 0)
        feitas = len(exe["rec"]["etapas"]) + 1
        with st.container(border=True):
            st.markdown(f'<div class="faixa-res">{AVISO}</div>', unsafe_allow_html=True)
            st.markdown(f"#### Etapa {min(feitas, total)} de {total} — {M.NOMES_ETAPA.get(pend['etapa'], pend['etapa'])}")
            st.caption(f"Perfil: {exe['rec']['perfil']['nome']}")
            leg = "; ".join(pend["legendas"])
            n = len(pend["legendas"])
            anexe = "anexe a foto" if n == 1 else f"anexe as {n} fotos, nesta ordem"
            if not n:
                passo3 = "Cole o prompt (esta classificação não tem fotos anexadas)."
            elif feitas == 1:
                passo3 = f"Cole o prompt e **{anexe}**: {leg}."
            elif pend["etapa"] == "auditor":
                passo3 = (f"Cole o prompt. Para uma leitura independente, use uma **conversa nova** e {anexe}: {leg}. "
                          "Na mesma conversa as fotos já estão lá, mas o chat verá a própria resposta anterior.")
            else:
                passo3 = f"Cole o prompt na mesma conversa (as fotos já estão lá) ou, numa conversa nova, {anexe}: {leg}."
            st.markdown(f"1. Copie o prompt abaixo (botão de copiar no canto do quadro, ao passar o mouse).\n"
                        f"2. Abra o chat da sua assinatura — [ChatGPT](https://chatgpt.com/), [Claude](https://claude.ai/new), [Gemini](https://gemini.google.com/) ou outro.\n"
                        f"3. {passo3}\n"
                        f"4. Copie a resposta inteira do chat, cole no campo abaixo e clique em **Usar esta resposta**.")
            st.code(pend["prompt"], language=None, wrap_lines=True, height=300)
            with st.form(key=f"form_{exe['rec']['id']}_{pend['etapa']}", border=False):
                texto = st.text_area("Resposta do chat", height=200, placeholder="Cole aqui a resposta do chat (o JSON).")
                enviar = st.form_submit_button("Usar esta resposta", type="primary")
            if ss.msg_manual:
                st.error(ss.msg_manual)
            if enviar:
                erro = M.validar_resposta_manual(pend["etapa"], texto)
                if erro:
                    ss.msg_manual = erro
                else:
                    ss.msg_manual = ""
                    processar_fila(resposta_manual=texto)
                st.rerun()
            if st.button("Cancelar classificação"):
                for e in ss.fila:
                    M.cancelar(e)
                    e["rec"]["lote"] = ss.lote
                    ss.registros.append(e["rec"])
                ss.fila = []
                ss.msg_manual = ""
                st.rerun()

    # ---- resultados
    if ss.registros:
        st.divider()
        r1, r2 = st.columns([4, 1])
        r1.markdown("### Resultados")
        if r2.button("Limpar resultados", use_container_width=True):
            ss.registros = []
            st.rerun()
        ultimo = ss.registros[-1]["lote"]
        do_lote = [r for r in ss.registros if r["lote"] == ultimo]
        if len(do_lote) >= 2:
            comparacao(do_lote)
        lotes = list(dict.fromkeys(r["lote"] for r in ss.registros))[::-1]
        for l in lotes:
            for r in [x for x in ss.registros if x["lote"] == l]:
                cartao(r)


# ------------------------------------------------------------------ aba Rubrica
with aba_rub:
    gk = st.selectbox("Grupo", list(KB["grupos"]), format_func=lambda x: f"{KB['grupos'][x]['nome']} ({KB['grupos'][x]['estudo']})", key="rb_grupo")
    g = KB["grupos"][gk]
    st.caption(f"{g['definicao']} — {g['estudo']} 2019, {g['secao']}.")
    linhas_pc = []
    for p in g["padroes"]:
        fx = [("", p["pc"])] if p.get("pc") else [("com elevador" if v == "sim" else "sem elevador", r) for v, r in p["variantes"].items()]
        for v, r in fx:
            linhas_pc.append({"Padrão": f"{p['cod']} {p['nome']}" + (f" — {v}" if v else ""), "Pc mín.": M.fmt(r["min"]), "Pc médio": M.fmt(r.get("med")),
                              "Pc máx.": M.fmt(r.get("max")), "Ir (anos)": p["ir"], "R": M.pct(p["r"])})
    st.dataframe(linhas_pc, hide_index=True)
    cab = "".join(f"<th>{esc(p['cod'])} {esc(p['nome'])}</th>" for p in g["padroes"])
    corpo = "".join(
        f"<tr><td><b>{a['id']}</b> {esc(a['nome'])}</td><td style='text-align:center'><b>{a['peso']}</b></td>"
        + "".join(f"<td>{esc(a['niveis'].get(p['cod']) or '—')}</td>" for p in g["padroes"]) + "</tr>" for a in g["atributos"])
    st.markdown(f'<div class="tab-rub"><table><thead><tr><th>Atributo</th><th>Peso</th>{cab}</tr></thead><tbody>{corpo}</tbody></table></div>',
                unsafe_allow_html=True)
    st.markdown("\n".join("- " + r for r in g["referencias"]))


# ------------------------------------------------------------------ aba Guia
with aba_guia:
    st.markdown(f"""
#### Como usar
1. Na barra lateral, escolha como acessar a IA: pela **sua assinatura** (perfil *Manual — copiar e colar*), por **chave de API** de um provedor ou por um **modelo local** (Ollama, LM Studio).
2. Na aba *Classificar*, envie fotos, uma descrição ou os dois. Legende as fotos ("Fachada", "Banheiro"…): o modelo usa as legendas como referência.
3. Clique em **Classificar**. Com vários perfis marcados, o app gera um quadro comparativo entre os modelos.
4. Baixe o relatório (.txt ou HTML para imprimir/PDF) ou os dados (.json). Todo relatório sai com o aviso **{AVISO}**.

#### Usar a sua assinatura (ChatGPT, Claude, Gemini) sem chave de API
- **Modo manual (qualquer chat):** o app mostra o prompt de cada etapa; você cola no chat da sua assinatura, anexa as fotos na ordem indicada e cola a resposta de volta. O app confere o JSON, faz a votação ponderada e monta o resultado.
- **Claude automático na conta de quem usa:** use a versão publicada no claude.ai ({LINK_VERSAO_CLAUDE}), que funciona depois que o professor a compartilhar. A Anthropic não permite usar a assinatura do Claude em aplicativos de terceiros como este.
- **ChatGPT:** a OpenAI só libera o uso do plano em aplicativos de código aberto locais com login próprio ("Sign in with ChatGPT"); este app ainda não implementa esse login.

#### Modelos de decisão (Jev e Clef)
- São modelos que **não escrevem texto**: recebem perguntas fechadas (sim/não, escolha, escala ordenada) e devolvem **probabilidades**. Cada atributo da rubrica vira uma pergunta em escala com os descritores do estudo, mais uma pergunta "dá para avaliar este atributo?".
- **Jev (TypeSafe):** crie a sua chave em console.typesafe.ai e use o perfil *Jev — TypeSafe*. Modelo `jev-latest`.
- **Clef (Cloudflare Workers AI):** use o perfil *Clef — Cloudflare*, com o **ID da sua conta** Cloudflare e um **token** com permissão de Workers AI. Modelos `clef` (mais preciso) ou `clef-flash` (mais rápido). Aceita até 4 fotos por chamada.
- **Clef aberto no seu servidor:** use *Outro modelo de decisão (API System One)* com a URL do servidor (ex.: SGLang em `http://localhost:30000/v1`).
- A votação ponderada, o índice, o Foc e os alertas são os mesmos dos outros perfis; só a leitura dos atributos muda. O auditor é uma releitura independente entre os padrões vizinhos, sem argumentos em texto.
- **As probabilidades são a confiança do modelo**, não a probabilidade objetiva de o imóvel pertencer a um padrão. Compare com os outros perfis marcando vários de uma vez.

#### Modelos locais (Ollama e LM Studio)
- Rodando o app no seu computador, os modelos locais funcionam **sem configurar CORS** (quem chama o modelo é o Python, não o navegador).
- **Ollama:** instale, baixe um modelo com visão (por exemplo `ollama pull gemma3` ou `ollama pull qwen2.5vl`), crie um perfil *Ollama (local)* e clique em *Listar modelos*. Ajuste *num_ctx* (padrão 16384) nas opções avançadas.
- **LM Studio:** carregue um modelo com visão, inicie o servidor na aba *Developer* e use o perfil *LM Studio (local)* (`http://localhost:1234/v1`).
- Se o app estiver publicado na nuvem (Streamlit Community Cloud), `localhost` é o servidor da nuvem: modelos locais não funcionam lá.

#### Método do classificador
1. **Tipologia.** O modelo identifica o grupo (ou o usuário o define), o que decide o estudo: VEIU (Barraco, Casa, Galpão, Cobertura) ou IUP (Apartamento, Escritório).
2. **Leitura dos atributos.** O modelo recebe a matriz de atributos do grupo (aba *Rubrica*) e, para cada atributo, aponta o padrão compatível, a evidência e a confiança, ou declara que não é observável.
3. **Votação ponderada.** O próprio app (não o modelo) calcula o padrão pela mediana ponderada. Pesos de 1 a 3 por atributo (ver *Rubrica*), multiplicados pela confiança (alta 1,0; média 0,7; baixa 0,4). Vale o *conjunto* das especificações (VEIU 3.6.1; IUP 3.3.1).
4. **Índice.** A posição na faixa do padrão (terço inferior, centro, superior) vem da dispersão dos votos: é uma *heurística didática*, não um critério dos estudos.
5. **Auditor.** Uma segunda leitura tenta refutar o resultado comparando com os padrões vizinhos. O auditor não altera o resultado: quem decide é o avaliador.

#### Cuidados que o app sinaliza
- **Padrão ≠ conservação.** Deterioração não rebaixa o padrão; vai para o estado de conservação (Quadro 1) e o Foc.
- **IUP no Método Evolutivo:** vedado (IUP 3.3.4).
- **Variantes com/sem elevador (IUP):** as faixas se sobrepõem entre padrões vizinhos; o resultado é sempre padrão + variante.
- **Lacunas entre faixas (VEIU)** e **faixas abertas** (Casa Luxo, Galpão Superior, Escritório Luxo).
- **Inconsistência no IUP:** o máximo do Apartamento Simples sem elevador aparece como 3,837 na p. 17 e como 3,827 na Tabela 5 e no Quadro A6; o app usa 3,827.

#### Privacidade
Fotos e textos vão do app para o provedor escolhido. Com modelos locais, nada sai do computador. As chaves de API ficam só na memória da sessão; se o app estiver publicado na nuvem, elas passam pelo servidor que hospeda o app. Não envie dados pessoais de terceiros.

**Cada um usa a própria conta.** O consumo de cada classificação vai para a conta dona da chave usada. O app não traz chave nenhuma: quem usa digita a sua, ou a configura no próprio computador (secrets.toml ou variável de ambiente). Quando a chave vem do computador, o app avisa embaixo do campo.

---
<span style="color:#9b1c1c;font-weight:700">{AVISO}.</span> Ferramenta didática independente, para o curso de Inteligência Artificial aplicada à Engenharia de Avaliações. Não é publicação do IBAPE/SP.
""", unsafe_allow_html=True)
