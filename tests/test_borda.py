"""Entradas hostis: link com colchete solto, Sitemap relativo no robots, JSON-LD quebrado, bytes inválidos,
resposta que não é HTML e host fora do ar. Nenhuma ferramenta pode cair com traceback (sem internet)."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
SCRIPTS = os.path.join(os.path.dirname(AQUI), "scripts")
sys.path.insert(0, AQUI)
sys.path.insert(0, SCRIPTS)
from servidor_local import Servidor  # noqa: E402
import comum  # noqa: E402

FERRAMENTAS = [("sonda", []), ("rastreio", ["--max-paginas", "5", "--atraso", "0"]), ("schema", []),
               ("velocidade", ["--sem-psi"])]


def ler_json(caminho):
    with open(caminho, encoding="utf-8") as fh:
        return json.load(fh)


def rodar(script, args):
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, script + ".py")] + args,
                       capture_output=True, text=True, timeout=240)
    return p.returncode, p.stdout + p.stderr


class TestUrlsMalformadas(unittest.TestCase):
    def test_helpers_nao_levantam(self):
        self.assertIsNone(comum.normalizar_url("http://[::1"))
        self.assertIsNone(comum.normalizar_url("x", "http://[bad"))
        self.assertIsNone(comum.normalizar_url("http://a.com:porta/"))
        self.assertIsNone(comum.juntar("https://a.com/", "http://[bad"))
        self.assertEqual(comum.juntar("https://a.com/x/", "../y"), "https://a.com/y")
        self.assertFalse(comum.url_valida("/relativo.xml"))
        self.assertFalse(comum.mesmo_site("http://[bad", "a.com"))
        self.assertFalse(comum.eh_estatico("http://[bad/x.js"))

    def test_buscar_url_relativa_vira_status_zero(self):
        r = comum.buscar("/sitemap.xml")
        self.assertEqual(r.status, 0)
        self.assertIn("ValueError", r.erro)

    def test_html_com_link_quebrado(self):
        f = comum.analisar_html('<a href="http://[::1">x</a><a href="/ok/">ok</a><img src="http://[x">'
                                '<link rel="canonical" href="http://[c"><link rel="alternate" hreflang="en" href="http://[h">',
                                "https://a.com/")
        self.assertEqual([l["href"] for l in f["links"]], ["https://a.com/ok/"])
        self.assertEqual(f["imagens"][0]["src"], "")
        self.assertIsNone(f["canonical"])
        self.assertEqual(f["hreflang"], [])


class TestFerramentasNaoCaem(unittest.TestCase):
    def test_site_hostil(self):
        with Servidor("_borda") as base, tempfile.TemporaryDirectory() as tmp:
            for u in (base, base + "/dados.json"):
                for nome, extra in FERRAMENTAS:
                    saida = os.path.join(tmp, nome + ".json")
                    cod, out = rodar(nome, [u, "--json", saida] + extra)
                    self.assertNotIn("Traceback", out, f"{nome} {u}\n{out[-2000:]}")
                    self.assertEqual(cod, 0, f"{nome} {u}")
                    self.assertTrue(os.path.exists(saida), nome)
            achados = {a["id"]: a for a in ler_json(os.path.join(tmp, "sonda.json"))["achados"]}
            self.assertEqual(achados["ROBOTS_SITEMAP"]["estado"], "falha")
            self.assertIn("/nao-existe.xml", achados["ROBOTS_SITEMAP"]["evidencia"])
            self.assertEqual(achados["JSONLD_PRESENTE"]["estado"], "falha")
            self.assertEqual(achados["HOME_200"]["estado"], "ok")

    def test_host_fora_do_ar(self):
        with tempfile.TemporaryDirectory() as tmp:
            for nome, extra in FERRAMENTAS:
                saida = os.path.join(tmp, nome + ".json")
                cod, out = rodar(nome, ["http://127.0.0.1:1", "--json", saida] + extra)
                self.assertNotIn("Traceback", out, f"{nome}\n{out[-2000:]}")
                rel = ler_json(saida)
                # quem acusa a disponibilidade como crítica é a sonda; as demais só não podem passar em branco
                grav = ("critico",) if nome != "schema" else ("critico", "importante")
                self.assertTrue(any(a["estado"] == "falha" and a["gravidade"] in grav for a in rel["achados"]),
                                f"{nome} não acusou o host fora do ar")

    def test_auditoria_completa_no_site_hostil(self):
        with Servidor("_borda") as base, tempfile.TemporaryDirectory() as tmp:
            cod, out = rodar("seo_scale", ["auditar", base, "--pasta", tmp, "--max-paginas", "5", "--sem-psi", "--sem-gsc"])
            self.assertEqual(cod, 0, out[-2000:])
            self.assertNotIn("não rodou", out)
            self.assertTrue(os.path.exists(os.path.join(tmp, "00-auditoria.md")))


if __name__ == "__main__":
    unittest.main()
