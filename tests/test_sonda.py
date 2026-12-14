"""Testes da sonda contra servidor local (sem internet). Variantes de host não são testáveis em 127.0.0.1."""
import http.server
import os
import shutil
import sys
import tempfile
import threading
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "scripts"))
from servidor_local import Servidor, FIXTURES  # noqa: E402
import sonda  # noqa: E402


class SitePreparado:
    """Copia a fixture para um tempdir, sobe o servidor e troca {{BASE}} pela URL real."""

    def __init__(self, nome):
        self.nome = nome

    def __enter__(self):
        self.tmp = tempfile.mkdtemp()
        self.raiz = os.path.join(self.tmp, "site")
        shutil.copytree(os.path.join(FIXTURES, "site_sonda", self.nome), self.raiz)
        self.srv = Servidor("site_sonda/" + self.nome)
        self.srv.raiz = self.raiz
        base = self.srv.__enter__()
        for pasta, _, arqs in os.walk(self.raiz):
            for a in arqs:
                if a.endswith((".html", ".xml", ".txt")):
                    p = os.path.join(pasta, a)
                    t = open(p, encoding="utf-8").read()
                    if "{{BASE}}" in t:
                        open(p, "w", encoding="utf-8").write(t.replace("{{BASE}}", base))
        return base

    def __exit__(self, *a):
        self.srv.__exit__(*a)
        shutil.rmtree(self.tmp, ignore_errors=True)


def por_id(R):
    return {a["id"]: a for a in R.achados}


class TestSonda(unittest.TestCase):
    def test_site_bom(self):
        with SitePreparado("bom") as base:
            R = sonda.executar(base + "/", sem_gsc=True, silencioso=True)
        a = por_id(R)
        for i in ("HOME_200", "TITULO_HOME", "DESCRICAO_HOME", "CANONICAL_HOST", "H1_UNICO", "HTML_PROPRIO_HOME",
                  "JSONLD_PRESENTE", "JSONLD_ID", "ERRO_404", "ROBOTS_200", "ROBOTS_SITEMAP", "SITEMAP_XML",
                  "HTML_PROPRIO_INTERNA", "SITEMAP_200", "PLACEHOLDER", "CACHE_ESTATICO", "BOT_GPTBOT", "BOT_BINGBOT",
                  "BOT_CHATGPT_USER"):
            self.assertEqual(a[i]["estado"], "ok", f"{i}: {a[i]['evidencia']}")
        self.assertEqual(a["HOST_VARIANTE"]["estado"], "aviso")  # 127.0.0.1 não tem variantes
        self.assertEqual(a["LLMS_TXT"]["estado"], "aviso")
        self.assertEqual(R.placar()["nota"], 100)
        self.assertEqual(a["BOT_GPTBOT"]["pilar"], "geo")
        self.assertEqual(a["BOT_GOOGLEBOT"]["pilar"], "tecnico")

    def test_site_ruim(self):
        with SitePreparado("ruim") as base:
            R = sonda.executar(base + "/", sem_gsc=True, silencioso=True)
        a = por_id(R)
        self.assertEqual(a["JSONLD_ID"]["estado"], "falha")
        self.assertEqual(a["ROBOTS_SITEMAP"]["estado"], "falha")
        self.assertEqual(a["SITEMAP_XML"]["estado"], "falha")
        self.assertEqual(a["BOT_GPTBOT"]["estado"], "falha")
        self.assertEqual(a["BOT_GPTBOT"]["gravidade"], "critico")
        self.assertEqual(a["BOT_CLAUDEBOT"]["estado"], "ok")
        self.assertEqual(a["PLACEHOLDER"]["estado"], "falha")
        self.assertTrue(a["PLACEHOLDER"]["urls"][0].endswith("/teste/"))
        self.assertEqual(a["ERRO_404"]["estado"], "ok")  # 404 real
        self.assertLess(R.placar()["nota"], 100)

    def test_soft_404(self):
        html = open(os.path.join(FIXTURES, "site_sonda", "bom", "index.html"), encoding="utf-8").read().encode()

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)

        httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            R = sonda.executar(f"http://127.0.0.1:{httpd.server_address[1]}/", sem_gsc=True, silencioso=True)
        finally:
            httpd.shutdown()
            httpd.server_close()
        a = por_id(R)
        self.assertEqual(a["ERRO_404"]["estado"], "falha")
        self.assertEqual(a["ERRO_404"]["pilar"], "tecnico")
        self.assertEqual(a["ERRO_404"]["gravidade"], "critico")

    def test_host_local(self):
        self.assertTrue(sonda.eh_host_local("127.0.0.1:8000"))
        self.assertTrue(sonda.eh_host_local("localhost:3000"))
        self.assertFalse(sonda.eh_host_local("www.exemplo.com.br"))


if __name__ == "__main__":
    unittest.main()
