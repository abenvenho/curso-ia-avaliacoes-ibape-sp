"""Testes do motor (rode com:  pytest testes). VÁLIDO SOMENTE PARA FINS DIDÁTICOS."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from classificador import motor as M  # noqa: E402


def test_foc_confere_com_tabela_2_dos_estudos():
    p = {"ir": 100, "r": 0}
    for idade, ec, k in [(50, "A", 0.6250), (2, "C", 0.9649), (30, "F", 0.5377), (80, "H", 0.0694), (60, "E", 0.4259)]:
        assert abs(M.calc_foc(p, idade, ec)["K"] - k) < 1e-4


def test_iup_usa_3827_no_apartamento_simples_sem_elevador():
    simples = M.padrao(M.KB["grupos"]["APARTAMENTO"], "1.1.2")
    assert simples["variantes"]["nao"]["max"] == 3.827


def test_leitura_tolerante_de_json():
    assert M.parse_json_loose('<think>x</think>```json\n{"a": 1,}\n```') == {"a": 1}
    assert M.parse_json_loose("Segue: {“x”: “y”}") == {"x": "y"}


def test_votacao_ponderada_casa_media():
    ext = {"atributos": [{"id": "A1", "nivel": "2.5", "confianca": "alta"}, {"id": "A3", "nivel": "2.5", "confianca": "alta"},
                         {"id": "A5", "nivel": "2.6", "confianca": "media"}, {"id": "A7", "nivel": "2,5", "confianca": "alta"}],
           "classificacao_global": {"padrao": "2.5"}}
    r = M.compute_result("CASA", ext, {})
    assert r["padrao"] == "2.5" and r["faixas"][0]["min"] <= r["faixas"][0]["sugerido"]["valor"] <= r["faixas"][0]["max"]


def test_apartamento_sem_elevador_informado_mostra_as_duas_variantes():
    ext = {"atributos": [{"id": "P1", "nivel": "1.1.3"}, {"id": "P2", "nivel": "1.1.3"}, {"id": "P7", "nivel": "1.1.3"}]}
    r = M.compute_result("APARTAMENTO", ext, {})
    assert {f["variante"] for f in r["faixas"]} == {"sim", "nao"}
    assert any("vedado" in a for a in r["alertas"])


def test_modo_manual_em_tres_etapas():
    perfil = M.novo_perfil("manual")
    exe = M.nova_execucao(perfil, {"tipologia": "AUTO", "texto": "Casa térrea " * 20, "fotos": [], "dados": {}})
    assert M.avancar(exe) == "aguardando" and exe["pendente"]["etapa"] == "tipologia"
    assert M.validar_resposta_manual("tipologia", '{"veredito": "mantem"}')  # resposta da etapa errada
    M.avancar(exe, resposta_manual='{"grupo": "CASA", "confianca": "alta"}')
    assert exe["pendente"]["etapa"] == "extração"
    M.avancar(exe, resposta_manual='{"atributos": [{"id": "A1", "nivel": "2.4"}, {"id": "A3", "nivel": "2.4"}, {"id": "A7", "nivel": "2.4"}]}')
    assert M.avancar(exe, resposta_manual='{"veredito": "mantem"}') == "concluido"
    assert exe["rec"]["resultado"]["padrao"] == "2.4" and M.AVISO in M.relatorio_texto(exe["rec"])
