"""
Servidor que IMITA as APIs de modelos de decisão (Jev/TypeSafe "System One" e Clef no Workers AI) para testes,
sem chave e sem internet. Confere o formato do pedido segundo a documentação e devolve probabilidades fixas.

Uso:  python testes/servidor_decisao_simulado.py 8765
  Jev simulado:   URL base http://127.0.0.1:8765/v1                       (provedor "Outro modelo de decisão")
  Clef simulado:  URL base http://127.0.0.1:8765/cf/accounts/{conta}/ai/run/@cf/cloudflare   (provedor Clef)
"""
from __future__ import annotations

import base64
import io
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PEDIDOS: list = []      # guardados para os testes inspecionarem
NIVEL_ALVO = {"valor": 0.6}   # posição relativa (0 = nível mais baixo, 1 = mais alto) que o simulador "enxerga"


def _erro(msg: str) -> tuple:
    return 422, {"detail": msg}


def _dims(b64: str) -> tuple:
    from PIL import Image
    im = Image.open(io.BytesIO(base64.b64decode(b64)))
    return im.size


def validar(body: dict, cloudflare: bool, headers) -> str | None:
    if not isinstance(body.get("model"), str) or not body["model"]:
        return "model ausente"
    if "state" not in body:
        return "state ausente"
    qs = body.get("questions")
    if not isinstance(qs, dict) or not qs:
        return "questions ausente"
    if cloudflare and len(qs) > 64:
        return "mais de 64 perguntas"
    for k, q in qs.items():
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}", k):
            return f"id de pergunta inválido: {k}"
        t = q.get("type")
        if t == "score":
            c = q.get("criteria")
            if not isinstance(c, list) or not (2 <= len(c) <= 10):
                return f"score {k}: criteria deve ter de 2 a 10 níveis"
        elif t == "choice":
            c = q.get("criteria")
            if not isinstance(c, dict) or not (2 <= len(c) <= 255):
                return f"choice {k}: criteria deve ter de 2 a 255 opções"
        elif t != "noul":
            return f"tipo desconhecido: {t}"
        if not q.get("instructions"):
            return f"{k}: instructions ausente"
    if cloudflare:
        if body["model"] not in ("clef", "clef-flash"):
            return "model deve ser clef ou clef-flash"
        imgs = body.get("images") or []
        if len(imgs) > 4:
            return "mais de 4 imagens"
        for im in imgs:
            if not (isinstance(im, str) and re.match(r"^data:image/(png|jpeg|webp);base64,", im)):
                return "imagem deve ser data URL"
        if "assets" in body:
            return "Clef não aceita assets"
    else:
        assets = body.get("assets") or {}
        if assets and headers.get("TypeSafe-Danger-Zone-Images") != "true":
            return "faltou o cabeçalho TypeSafe-Danger-Zone-Images"
        texto_estado = json.dumps(body["state"], ensure_ascii=False)
        for ref, a in assets.items():
            if ref not in texto_estado:
                return f"asset não referenciado: {ref}"
            if a.get("format") not in ("png", "jpg", "jpeg") or "data_base64" not in a:
                return "asset mal formado"
            w, h = _dims(a["data_base64"])
            if not (280 <= w <= 1568 and 280 <= h <= 1568 and 78_400 <= w * h <= 2_458_624):
                return f"imagem fora dos limites do Jev: {w}x{h}"
        if body.get("images"):
            return "Jev não aceita images"
    return None


def responder(body: dict) -> dict:
    ans = {}
    for k, q in body["questions"].items():
        t = q["type"]
        if t == "noul":
            ans[k] = {"type": "noul", "noul": 0.9}
        elif t == "score":
            n = len(q["criteria"])
            alvo = NIVEL_ALVO["valor"] * (n - 1)
            pesos = [max(0.0, 1.0 - abs(i - alvo) / 1.5) for i in range(n)]
            s = sum(pesos)
            pr = {str(i): w / s for i, w in enumerate(pesos)}
            ans[k] = {"type": "score", "score": sum(i * pr[str(i)] for i in range(n)), "confidence": 0.6,
                      "legend": {str(i): c for i, c in enumerate(q["criteria"])}, "probabilities": pr}
        else:
            ops = list(q["criteria"])
            pref = "CASA" if "CASA" in ops else "mantem" if "mantem" in ops else "C" if "C" in ops else ops[0]
            resto = (1 - 0.8) / (len(ops) - 1)
            pr = {o: (0.8 if o == pref else resto) for o in ops}
            ans[k] = {"type": "choice", "choice": pref, "confidence": 0.7, "probabilities": pr}
    return {"model": body["model"], "answers": ans, "usage": {"input_tokens": 1234, "output_tokens": len(ans)}}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):  # silencioso
        pass

    def _json(self, code: int, obj: dict) -> None:
        dados = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(dados)))
        self.end_headers()
        self.wfile.write(dados)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        if self.path.endswith("/v1/models"):
            return self._json(200, {"data": [{"id": "jev-latest"}, {"id": "jev-1.14.0"}]})
        self._json(404, {"detail": "não encontrado"})

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(n) or b"{}")
        if self.headers.get("Authorization") != "Bearer chave-teste":
            return self._json(401, {"detail": "Invalid API key"} if "/cf/" not in self.path else
                              {"success": False, "errors": [{"code": 10000, "message": "Authentication error"}]})
        cf = "/cf/" in self.path
        if cf:
            m = re.search(r"/cf/accounts/([^/]+)/ai/run/@cf/cloudflare/([^/]+)$", self.path)
            if not m or m.group(1) != "conta-teste":
                return self._json(404, {"success": False, "errors": [{"message": "No route for that URI"}]})
            if m.group(2) != body.get("model"):
                return self._json(400, {"success": False, "errors": [{"message": "model diverge do endereço"}]})
        elif not self.path.endswith("/v1/systemone"):
            return self._json(404, {"detail": "não encontrado"})
        PEDIDOS.append({"path": self.path, "body": body, "headers": dict(self.headers)})
        erro = validar(body, cf, self.headers)
        if erro:
            return self._json(422, {"detail": erro}) if not cf else self._json(400, {"success": False, "errors": [{"message": erro}]})
        r = responder(body)
        self._json(200, {"result": r, "success": True, "errors": [], "messages": []} if cf else r)


def iniciar(porta: int = 0) -> ThreadingHTTPServer:
    srv = ThreadingHTTPServer(("127.0.0.1", porta), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":
    p = int(sys.argv[1]) if len(sys.argv) > 1 else 8765
    iniciar(p)
    print(f"Servidor de decisão simulado em http://127.0.0.1:{p} (chave: chave-teste; conta Cloudflare: conta-teste)")
    threading.Event().wait()
