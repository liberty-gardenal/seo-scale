"""Testes do módulo comum: rede, leitura de HTML, robots e contrato de achados."""
import os
import sys
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(AQUI, "..", "scripts"))

import comum  # noqa: E402
from servidor_local import Servidor  # noqa: E402

HTML = ('<html lang="pt-BR"><head><title> Oi  mundo </title><meta name="description" content="desc">'
        '<meta name="robots" content="noindex, follow"><link rel="canonical" href="/a">'
        '<script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"Organization","@id":"x#o"},{"@type":"WebSite"}]}</script>'
        '<script type="application/ld+json">{quebrado</script><script src="a.js"></script></head>'
        '<body><h1>Título</h1><h2>Pergunta?</h2><p>texto aqui com palavras</p><a href="/b">B</a>'
        '<a href="https://outro.com/" rel="nofollow">fora</a><a href="tel:+5511999999999">tel</a><img src="i.png"></body></html>')


class TestHTML(unittest.TestCase):
    def setUp(self):
        self.d = comum.analisar_html(HTML, "https://site.com.br/x")

    def test_fatos(self):
        d = self.d
        self.assertEqual(d["title"], "Oi mundo")
        self.assertEqual(d["canonical"], "https://site.com.br/a")
        self.assertEqual(d["h1"], ["Título"])
        self.assertTrue(d["noindex"])
        self.assertEqual(d["lang"], "pt-BR")
        self.assertEqual(d["scripts_bloqueantes"], 1)

    def test_links(self):
        hrefs = {l["href"]: l for l in self.d["links"]}
        self.assertTrue(hrefs["https://site.com.br/b"]["interno"])
        self.assertTrue(hrefs["https://outro.com/"]["nofollow"])
        self.assertEqual(len(hrefs), 2)  # tel: fica fora

    def test_jsonld(self):
        self.assertEqual(len(self.d["jsonld_objs"]), 1)
        self.assertEqual(len(self.d["jsonld_erros"]), 1)
        tipos = [n["@type"] for n in comum.tipos_jsonld(self.d["jsonld_objs"])]
        self.assertEqual(tipos, ["Organization", "WebSite"])


class TestRobots(unittest.TestCase):
    def test_regra_mais_longa(self):
        g = {"*": [("disallow", "/admin/"), ("allow", "/admin/publico/")], "gptbot": [("disallow", "/")]}
        self.assertFalse(comum.robots_permite(g, "Googlebot", "/admin/x"))
        self.assertTrue(comum.robots_permite(g, "Googlebot", "/admin/publico/y"))
        self.assertFalse(comum.robots_permite(g, "GPTBot/1.2", "/"))
        self.assertTrue(comum.robots_permite(g, "Googlebot", "/"))


class TestRede(unittest.TestCase):
    def test_redirect_status_e_ua(self):
        with Servidor("_exemplo") as base:
            r = comum.buscar(base + "/antiga/")
            self.assertEqual(r.status, 200)
            self.assertEqual(r.saltos, 1)
            self.assertTrue(r.final.endswith("/sobre/"))
            self.assertEqual(comum.buscar(base + "/nada/").status, 404)
            self.assertEqual(comum.buscar(base + "/sumiu/").status, 410)
            self.assertEqual(comum.buscar(base + "/", ua=comum.BOTS["GPTBot"]).status, 403)
            self.assertEqual(comum.cabeca(base + "/antiga/").status, 301)

    def test_erro_de_rede_nao_levanta(self):
        r = comum.buscar("http://127.0.0.1:9/", timeout=2)
        self.assertEqual(r.status, 0)
        self.assertTrue(r.erro)


class TestContrato(unittest.TestCase):
    def test_nota_ponderada(self):
        rel = comum.Relatorio("teste", "x", silencioso=True)
        rel.add("A", "tecnico", "critico", True, "a")
        rel.add("B", "conteudo", "menor", False, "b")
        rel.add("C", "geo", "importante", False, "c", aviso=True)
        self.assertEqual(rel.placar(), {"passa": 1, "total": 2, "nota": 83})
        j = rel.json()
        self.assertEqual(j["ferramenta"], "teste")
        self.assertEqual(len(j["achados"]), 3)


if __name__ == "__main__":
    unittest.main()
