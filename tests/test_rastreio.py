"""Testes do rastreio.py contra o site local `fixtures/site_rastreio` (sem internet)."""
import contextlib
import os
import shutil
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "scripts"))

from servidor_local import FIXTURES, Servidor  # noqa: E402
import rastreio  # noqa: E402


@contextlib.contextmanager
def site_temporario(arquivos):
    """Serve um site montado na hora ({caminho: html}); devolve a base."""
    pasta = tempfile.mkdtemp()
    try:
        for caminho, html in arquivos.items():
            destino = os.path.join(pasta, caminho)
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            with open(destino, "w", encoding="utf-8") as fh:
                fh.write(html)
        s = Servidor("site_rastreio")
        s.raiz, s.cfg = pasta, {}
        with s as base:
            yield base
    finally:
        shutil.rmtree(pasta, ignore_errors=True)


class RastreioFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sitemap = os.path.join(FIXTURES, "site_rastreio", "sitemap.xml")
        cls.srv = Servidor("site_rastreio")
        cls.base = cls.srv.__enter__()
        locs = ["/", "/servicos/", "/orfa/", "/sumiu-do-sitemap/", "/privado/"]
        with open(cls.sitemap, "w", encoding="utf-8") as fh:
            fh.write('<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                     + "".join(f"<url><loc>{cls.base}{l}</loc></url>" for l in locs) + "</urlset>")
        cls.rel, cls.paginas = rastreio.executar(cls.base + "/", max_paginas=60, atraso=0, silencioso=True)
        cls.ach = {a["id"]: a for a in cls.rel.achados}

    @classmethod
    def tearDownClass(cls):
        cls.srv.__exit__(None, None, None)
        if os.path.exists(cls.sitemap):
            os.remove(cls.sitemap)

    def falha_com(self, id, *trechos):
        a = self.ach.get(id)
        self.assertIsNotNone(a, id)
        self.assertEqual(a["estado"], "falha", id)
        for t in trechos:
            self.assertTrue(any(t in u for u in a["urls"]), f"{id}: {t} não está em {a['urls']}")

    def test_titulo_duplicado(self):
        self.falha_com("TITULO_DUPLICADO", "/servicos/", "/sobre/")

    def test_pagina_orfa_so_no_sitemap(self):
        self.falha_com("PAGINAS_ORFAS", "/orfa/")
        p = self.paginas[self.base + "/orfa/"]
        self.assertIsNone(p["prof"])
        self.assertTrue(p["no_sitemap"])

    def test_profundidade(self):
        self.assertEqual(self.paginas[self.base + "/"]["prof"], 0)
        self.assertEqual(self.paginas[self.base + "/fina/"]["prof"], 1)

    def test_link_para_404(self):
        self.falha_com("LINKS_PARA_4XX", "/nao-existe/")
        self.assertEqual(self.paginas[self.base + "/nao-existe/"]["status"], 404)

    def test_redirect_301_linkado(self):
        self.falha_com("LINKS_PARA_REDIRECT", "/antiga/")
        self.assertEqual(self.paginas[self.base + "/antiga/"]["status"], 301)

    def test_noindex_muito_linkado(self):
        self.falha_com("NOINDEX_LINKADO", "/privado/")
        self.assertFalse(self.paginas[self.base + "/privado/"]["indexavel"])

    def test_canonical_para_home(self):
        self.falha_com("CANONICAL_DIVERGENTE", "/canonical-home/")
        self.assertEqual(self.paginas[self.base + "/canonical-home/"]["motivo"], "canonical para outra URL")

    def test_pagina_fina(self):
        self.falha_com("CONTEUDO_FINO", "/fina/")

    def test_quase_duplicado_e_exato(self):
        self.falha_com("QUASE_DUPLICADO", "/duplicada-a/", "/duplicada-b/")
        self.falha_com("DUPLICADO_EXATO", "/identica-a/", "/identica-b/")
        quase = {u for par in self.rel.dados["duplicados"]["quase"] for u in (par["a"], par["b"])}
        self.assertNotIn(self.base + "/identica-a/", quase)

    def test_imagem_sem_alt(self):
        self.falha_com("IMAGENS_SEM_ALT", "/sem-alt/")
        self.falha_com("IMAGENS_SEM_DIMENSOES", "/sem-alt/")

    def test_sitemap_com_404(self):
        self.falha_com("SITEMAP_NAO_200", "/sumiu-do-sitemap/", "/privado/")

    def test_robots_bloqueia(self):
        self.assertIn(self.base + "/bloqueada/", self.rel.dados["bloqueadas_robots"])
        self.assertNotIn(self.base + "/bloqueada/", self.paginas)

    def test_dados_e_contrato(self):
        d = self.rel.dados
        self.assertEqual(d["total_paginas"], len(self.paginas))
        self.assertEqual(d["profundidade_maxima"], 1)
        self.assertEqual(d["status"]["404"], 2)  # /nao-existe/ e /sumiu-do-sitemap/
        self.assertEqual(set(d["paginas"][0]), {"url", "status", "titulo", "palavras", "profundidade", "entradas", "indexavel"})
        self.assertIn("OK", {a["estado"].upper() for a in self.rel.achados})
        self.assertIsNotNone(self.rel.placar()["nota"])

    def test_csv(self):
        with tempfile.TemporaryDirectory() as t:
            caminho = os.path.join(t, "r.csv")
            rastreio.gravar_csv(caminho, self.paginas)
            linhas = open(caminho, encoding="utf-8").read().splitlines()
        self.assertEqual(linhas[0].split(",")[:3], ["url", "status", "final"])
        self.assertEqual(len(linhas), len(self.paginas) + 1)


class RastreioSintetico(unittest.TestCase):
    def test_canonical_home_em_massa_e_casca_vazia(self):
        pag = '<!doctype html><html lang="pt-BR"><head><title>App</title><link rel="canonical" href="/"></head><body><a href="/p%d/">x</a><div id="root"></div></body></html>'
        arqs = {"index.html": pag % 1}
        for i in range(1, 5):
            arqs[f"p{i}/index.html"] = pag % (i + 1)
        with site_temporario(arqs) as base:
            rel, _ = rastreio.executar(base + "/", max_paginas=10, atraso=0, silencioso=True)
        ach = {a["id"]: a for a in rel.achados}
        self.assertEqual(ach["CANONICAL_HOME_MASSA"]["estado"], "falha")
        self.assertEqual(ach["CASCA_VAZIA"]["estado"], "falha")

    def test_placeholder_e_link_externo_quebrado(self):
        with Servidor("site_rastreio") as externo:
            ext = externo.replace("127.0.0.1", "localhost") + "/nao-existe/"
            home = f'<!doctype html><html lang="pt-BR"><head><title>Loja</title></head><body><a href="/teste-pagina/">t</a> <a href="{ext}">fora</a></body></html>'
            arqs = {"index.html": home, "teste-pagina/index.html": "<html><head><title>Teste</title></head><body>oi</body></html>"}
            with site_temporario(arqs) as base:
                rel, _ = rastreio.executar(base + "/", max_paginas=10, atraso=0, silencioso=True)
        ach = {a["id"]: a for a in rel.achados}
        self.assertEqual(ach["PLACEHOLDER_INDEXAVEL"]["estado"], "falha")
        self.assertEqual(ach["LINKS_EXTERNOS_QUEBRADOS"]["estado"], "falha")


if __name__ == "__main__":
    unittest.main()
