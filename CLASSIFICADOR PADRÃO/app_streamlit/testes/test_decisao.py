"""Testes dos modelos de decisão contra o servidor simulado (rode com:  pytest testes). VÁLIDO SOMENTE PARA FINS DIDÁTICOS."""
import base64
import io
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from classificador import decisao as D  # noqa: E402
from classificador import motor as M  # noqa: E402
import servidor_decisao_simulado as S  # noqa: E402


@pytest.fixture(scope="module")
def srv():
    s = S.iniciar(0)
    yield f"http://127.0.0.1:{s.server_address[1]}"
    s.shutdown()


def foto(w, h):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (120, 140, 160)).save(buf, format="JPEG")
    return base64.b64encode(buf.getvalue()).decode()


TEXTO = "Sobrado com três dormitórios, pisos cerâmicos, caixilhos de alumínio comuns e telhado cerâmico. " * 3


def perfil_jev(base):
    return {**M.novo_perfil("systemone"), "base": base + "/v1", "chave": "chave-teste", "modelo": "jev-latest"}


def perfil_jev_oficial(base):  # mesmo provedor "jev", só trocando a URL para o simulador
    return {**M.novo_perfil("jev"), "base": base + "/v1", "chave": "chave-teste"}


def perfil_clef(base):
    return {**M.novo_perfil("clef"), "base": base + "/cf/accounts/{conta}/ai/run/@cf/cloudflare", "chave": "chave-teste", "conta": "conta-teste"}


def rodar(perfil, fotos=(), tipologia="AUTO"):
    ent = {"tipologia": tipologia, "texto": TEXTO, "dados": {"idadeAparente": "10"},
           "fotos": [{"legenda": f"vista {i}", "b64": b, "mime": "image/jpeg"} for i, b in enumerate(fotos, 1)]}
    exe = M.nova_execucao(perfil, ent)
    assert M.avancar(exe) == "concluido"
    return exe["rec"]


def test_perfis_novos_comecam_sem_chave_e_com_modelo_padrao():
    for prov in ("jev", "clef", "systemone"):
        p = M.novo_perfil(prov)
        assert p["chave"] == "" and p["conta"] == ""
    assert M.novo_perfil("jev")["modelo"] == "jev-latest" and M.novo_perfil("clef")["modelo"] == "clef"


def test_jev_pipeline_completo_com_fotos(srv):
    S.PEDIDOS.clear()
    rec = rodar(perfil_jev_oficial(srv), [foto(1024, 768), foto(1024, 150)])   # a segunda é panorâmica estreita
    assert not rec.get("erro"), rec.get("erro")
    assert rec["tipologia"]["grupo"] == "CASA" and rec["resultado"]["padrao"]
    assert [e["etapa"] for e in rec["etapas"]] == ["tipologia", "extração", "auditor"]
    assert rec["auditor"]["veredito"] == "mantem"
    corpo = S.PEDIDOS[1]["body"]
    assert len(corpo["assets"]) == 2 and S.PEDIDOS[1]["headers"].get("TypeSafe-Danger-Zone-Images") == "true"
    n_attr = len(M.KB["grupos"]["CASA"]["atributos"])
    assert len(corpo["questions"]) == 2 * n_attr + 2
    txt = M.relatorio_texto(rec)
    assert M.AVISO in txt and "Modelo de decisão" in txt


def test_jev_sem_fotos_manda_estado_em_texto_e_sem_cabecalho(srv):
    S.PEDIDOS.clear()
    rec = rodar(perfil_jev_oficial(srv))
    assert not rec.get("erro")
    assert isinstance(S.PEDIDOS[0]["body"]["state"], str) and "assets" not in S.PEDIDOS[0]["body"]
    assert "TypeSafe-Danger-Zone-Images" not in S.PEDIDOS[0]["headers"]


def test_clef_envelope_cloudflare_e_limite_de_4_fotos(srv):
    S.PEDIDOS.clear()
    rec = rodar(perfil_clef(srv), [foto(800, 600)] * 5)
    assert not rec.get("erro"), rec.get("erro")
    assert len(S.PEDIDOS[0]["body"]["images"]) == 4
    assert any("no máximo 4" in a for a in rec["alertasExecucao"])
    assert rec["resultado"]["padrao"]


def test_clef_flash_e_apartamento_com_elevador(srv):
    rec = rodar({**perfil_clef(srv), "modelo": "clef-flash"}, tipologia="APARTAMENTO")
    assert not rec.get("erro"), rec.get("erro")
    assert rec["resultado"]["variante"] == "sim"          # noul do elevador = 0,9


def test_clef_sem_id_da_conta_da_erro_claro(srv):
    rec = rodar({**perfil_clef(srv), "conta": ""})
    assert "ID da conta" in rec["erro"]


def test_chave_errada_da_erro_claro(srv):
    rec = rodar({**perfil_jev(srv), "chave": "outra"})
    assert "401" in rec["erro"] and "chave" in rec["erro"].lower()
    rec = rodar({**perfil_clef(srv), "chave": "outra"})
    assert "401" in rec["erro"] and "Authentication error" in rec["erroDetalhe"]


def test_testar_conexao_e_listar_modelos(srv):
    assert D.testar(perfil_jev(srv))["answers"]["teste"]["noul"] == 0.9
    assert "jev-latest" in M.listar_modelos(perfil_jev(srv))
    assert M.listar_modelos(perfil_clef(srv)) == ["clef", "clef-flash"]


@pytest.mark.parametrize("gkey", list(M.KB["grupos"]))
def test_todas_as_tipologias_respeitam_os_limites_da_api(srv, gkey):
    S.PEDIDOS.clear()
    for nivel in (0.0, 0.4, 1.0):   # 0,4 evita empate entre dois níveis
        S.NIVEL_ALVO["valor"] = nivel
        rec = rodar(perfil_clef(srv), tipologia=gkey)
        assert not rec.get("erro"), (gkey, rec.get("erro"))
        cods = [p["cod"] for p in M.KB["grupos"][gkey]["padroes"]]
        esperado = cods[round(nivel * (len(cods) - 1))]
        assert rec["resultado"]["padrao"] == esperado, (gkey, nivel, rec["resultado"]["padrao"])
    S.NIVEL_ALVO["valor"] = 0.6


def test_ajuste_de_imagem_para_os_limites_do_jev():
    from PIL import Image
    for w, h in [(1024, 150), (200, 200), (2000, 1600), (100, 1500)]:
        b, _ = D.ajustar_imagem_jev(foto(w, h))
        W, H = Image.open(io.BytesIO(base64.b64decode(b))).size
        assert 280 <= W <= 1568 and 280 <= H <= 1568 and W * H <= 2_458_624, (w, h, W, H)


def test_atributo_nao_observavel_vira_null():
    g = M.KB["grupos"]["CASA"]
    ans = {f"obs_{a['id']}": {"noul": 0.2} for a in g["atributos"]}
    ans["obs_A1"] = {"noul": 0.95}
    ans["niv_A1"] = {"probabilities": {"4": 0.7, "5": 0.3}}
    obj = D.converter_extracao("CASA", ans)
    niveis = {a["id"]: a["nivel"] for a in obj["atributos"]}
    assert niveis["A1"] == "2.5" and all(v is None for k, v in niveis.items() if k != "A1")
