"""Testes do revisar.py (sem internet; URL via servidor local)."""
import csv
import io
import os
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "scripts"))
from servidor_local import Servidor  # noqa: E402
import comum  # noqa: E402
import revisar  # noqa: E402

FX = os.path.join(AQUI, "fixtures", "revisar")
revisar.PAUSA_LINKS = 0


def rodar(alvos, ymyl=False, palavras_min=300):
    R = comum.Relatorio("t", "t", silencioso=True)
    for a in alvos:
        revisar.revisar_alvo(R, revisar.carregar(a), ymyl, palavras_min)
    return {a["id"]: a for a in R.achados}


class TestTexto(unittest.TestCase):
    def test_md_bom(self):
        a = rodar([os.path.join(FX, "bom.md")], palavras_min=150)
        for i, x in a.items():
            self.assertEqual(x["estado"], "ok", f"{i}: {x['evidencia']}")
        self.assertIn("TEXTO_RESPOSTA_DIRETA", a)

    def test_md_ruim(self):
        a = rodar([os.path.join(FX, "ruim.md")])
        for i in ("TEXTO_TITULO", "TEXTO_DESCRICAO", "TEXTO_H1", "TEXTO_PLACEHOLDER", "TEXTO_CONTATO_EXEMPLO",
                  "TEXTO_PROMESSA", "TEXTO_SUPERLATIVO", "TEXTO_TRAVESSAO", "TEXTO_TAMANHO", "TEXTO_H2_MIN"):
            self.assertEqual(a[i]["estado"], "falha", i)
        self.assertEqual(a["TEXTO_PLACEHOLDER"]["gravidade"], "critico")
        self.assertEqual(a["TEXTO_NUMERO_SEM_FONTE"]["estado"], "aviso")
        self.assertEqual(a["TEXTO_SELO_AVALIACAO"]["estado"], "aviso")

    def test_ymyl(self):
        a = rodar([os.path.join(FX, "ruim.md")], ymyl=True)
        self.assertEqual(a["TEXTO_SUPERLATIVO"]["gravidade"], "critico")
        self.assertEqual(a["TEXTO_YMYL_REGISTRO"]["estado"], "falha")
        self.assertEqual(a["TEXTO_YMYL_REGISTRO"]["gravidade"], "critico")
        b = rodar([os.path.join(FX, "bom.md")], ymyl=True, palavras_min=1)
        self.assertEqual(b["TEXTO_YMYL_REGISTRO"]["estado"], "falha")

    def test_faq_fora_do_texto(self):
        a = rodar([os.path.join(FX, "faq.html")])
        self.assertEqual(a["TEXTO_FAQ_VISIVEL"]["estado"], "falha")
        self.assertIn("vinagre", a["TEXTO_FAQ_VISIVEL"]["evidencia"])
        self.assertNotIn("secagem", a["TEXTO_FAQ_VISIVEL"]["evidencia"])

    def test_alvo_inexistente(self):
        a = rodar([os.path.join(FX, "nao-existe.md")])
        self.assertEqual(a["TEXTO_ACESSO"]["estado"], "falha")

    def test_url_servidor_local(self):
        with Servidor("revisar/pagina") as base:
            a = rodar([base + "/"])
        self.assertEqual(a["TEXTO_TITULO"]["estado"], "ok")
        self.assertEqual(a["TEXTO_H1"]["estado"], "ok")
        self.assertEqual(a["TEXTO_RESPOSTA_DIRETA"]["estado"], "ok")
        self.assertEqual(a["TEXTO_LINKS_QUEBRADOS"]["estado"], "falha")
        self.assertIn("/sumiu/", a["TEXTO_LINKS_QUEBRADOS"]["evidencia"])
        self.assertEqual(a["TEXTO_LINKS_REDIRECT"]["estado"], "falha")
        self.assertEqual(a["TEXTO_LINKS_INTERNOS"]["estado"], "ok")


class TestDuplicados(unittest.TestCase):
    def test_paragrafo_repetido(self):
        g = revisar.agrupar_duplicados([os.path.join(FX, "dup_a.md"), os.path.join(FX, "dup_b.md")], 25)
        self.assertEqual(len(g), 1)
        self.assertEqual(len(g[0]["alvos"]), 2)
        self.assertTrue(g[0]["texto"].startswith("Nosso atendimento"))

    def test_pasta(self):
        alvos = [x for x in revisar.expandir([FX]) if "dup_" in x]
        self.assertEqual(len(alvos), 2)

    def test_sem_repeticao(self):
        self.assertEqual(revisar.agrupar_duplicados([os.path.join(FX, "bom.md"), os.path.join(FX, "dup_a.md")], 25), [])


class TestPlanilha(unittest.TestCase):
    def test_csv(self):
        linhas = revisar.gerar_planilha(revisar.ler_rastreio_csv(os.path.join(FX, "rastreio.csv")))
        achou = {(l["url"], l["campo"], l["problema"].split(" (")[0]) for l in linhas}
        self.assertIn(("https://exemplo.com.br/", "title", "curto"), achou)
        self.assertIn(("https://exemplo.com.br/", "description", "ausente"), achou)
        self.assertIn(("https://exemplo.com.br/c/", "title", "longo"), achou)
        self.assertIn(("https://exemplo.com.br/b/", "h1", "ausente"), achou)
        self.assertIn(("https://exemplo.com.br/b/", "description", "longo"), achou)
        dup = [l for l in linhas if l["campo"] == "title" and l["problema"].startswith("duplicado")]
        self.assertEqual(len(dup), 2)
        self.assertIn("duplicado com 1 páginas", dup[0]["problema"])
        self.assertTrue(all(l["status"] == "pendente" and l["valor_novo"] == "" for l in linhas))

    def test_json_tolerante(self):
        pgs = [{"url": "https://exemplo.com.br/x/", "titulo": "", "descricao": "d" * 80, "h1": ["Um"], "status": 200},
               {"url": "https://exemplo.com.br/y/", "titulo": "t" * 30, "descricao": "d" * 80, "h1": ["Um"], "status": 404}]
        for dados in ({"paginas": pgs}, {"x": {"paginas": pgs}}, pgs):
            self.assertEqual(revisar.achar_paginas(dados), pgs)
        linhas = revisar.gerar_planilha(pgs)
        self.assertEqual([(l["url"], l["campo"], l["problema"]) for l in linhas],
                         [("https://exemplo.com.br/x/", "title", "ausente")])

    def test_cli_csv(self):
        with tempfile.TemporaryDirectory() as d:
            saida = os.path.join(d, "s.csv")
            rc = revisar.main(["planilha", "--rastreio-csv", os.path.join(FX, "rastreio.csv"), "--csv", saida])
            self.assertEqual(rc, 0)
            linhas = list(csv.DictReader(open(saida, encoding="utf-8-sig")))
            self.assertEqual(list(linhas[0].keys()), revisar.COLUNAS)


if __name__ == "__main__":
    unittest.main()
