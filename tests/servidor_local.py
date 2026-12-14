"""Servidor HTTP local para os testes (sem internet).

Serve uma pasta de `tests/fixtures/<nome>/` numa porta livre, com três extras configuráveis por
um arquivo `_config.json` na raiz da pasta servida:

    {
      "redirects": {"/antiga/": [301, "/nova/"], "/http-loop/": [302, "/http-loop/"]},
      "headers":   {"/assets/app-1a2b3c4d.js": {"Cache-Control": "public, max-age=31536000, immutable"}},
      "status":    {"/sumiu/": 410},
      "bloquear_ua": {"GPTBot": 403}
    }

Regras: `/x/` serve `x/index.html`; arquivo inexistente dá 404 real (com corpo HTML).
Uso nos testes:

    from servidor_local import Servidor
    with Servidor("site_rastreio") as base:   # base = "http://127.0.0.1:PORTA"
        ...
"""
import json
import os
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def _handler(raiz, cfg):
    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **k):
            super().__init__(*a, directory=raiz, **k)

        def log_message(self, *a):
            pass

        def _caminho(self):
            return self.path.split("?", 1)[0].split("#", 1)[0]

        def _extra(self):
            p = self._caminho()
            ua = self.headers.get("User-Agent", "")
            for nome, st in cfg.get("bloquear_ua", {}).items():
                if nome.lower() in ua.lower():
                    self._resposta(st, b"<html><body>bloqueado</body></html>")
                    return True
            if p in cfg.get("redirects", {}):
                st, dest = cfg["redirects"][p]
                self.send_response(st)
                self.send_header("Location", dest)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return True
            if p in cfg.get("status", {}):
                self._resposta(cfg["status"][p], b"<html><body>status configurado</body></html>")
                return True
            return False

        def _resposta(self, st, corpo):
            self.send_response(st)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(corpo)

        def end_headers(self):
            for k, v in cfg.get("headers", {}).get(self._caminho(), {}).items():
                self.send_header(k, v)
            super().end_headers()

        def send_error(self, code, message=None, explain=None):
            self._resposta(code, f"<html><head><title>{code}</title></head><body><h1>{code}</h1></body></html>".encode())

        def do_GET(self):
            if not self._extra():
                super().do_GET()

        def do_HEAD(self):
            if not self._extra():
                super().do_HEAD()
    return H


class Servidor:
    def __init__(self, nome):
        self.raiz = os.path.join(FIXTURES, nome)
        cfg_path = os.path.join(self.raiz, "_config.json")
        self.cfg = {}
        if os.path.exists(cfg_path):
            with open(cfg_path, encoding="utf-8") as fh:
                self.cfg = json.load(fh)

    def __enter__(self):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _handler(self.raiz, self.cfg))
        self.t = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.t.start()
        return f"http://127.0.0.1:{self.httpd.server_address[1]}"

    def __exit__(self, *a):
        self.httpd.shutdown()
        self.httpd.server_close()
