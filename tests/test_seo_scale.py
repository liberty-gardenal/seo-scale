"""Testes do orquestrador: consolidação, dedupe, prioridade, comparar, relatório e auditar (servidor local)."""
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "scripts"))
import seo_scale  # noqa: E402
from test_sonda import SitePreparado  # noqa: E402


def ach(id, pilar="tecnico", grav="importante", estado="falha", urls=None, esforco="baixo", titulo=None):
    return {"id": id, "pilar": pilar, "gravidade": grav, "estado": estado, "titulo": titulo or id.title(),
            "evidencia": "ev", "urls": urls or [], "correcao": "corrigir " + id, "esforco": esforco}


def rel(ferramenta, achados):
    return {"ferramenta": ferramenta, "versao": "1.0", "alvo": "https://x/", "data": "2026-01-01 10:00",
            "placar": {}, "achados": achados, "dados": {}}


def silencio(f, *a, **k):
    with redirect_stdout(io.StringIO()):
        return f(*a, **k)


class TestConsolidacao(unittest.TestCase):
    def setUp(self):
        self.sonda = rel("sonda", [ach("SITEMAP_XML", grav="critico", estado="ok"),
                                   ach("TITULO_DUP", "conteudo", "importante", urls=["https://x/a", "https://x/b"]),
                                   ach("CACHE", "velocidade", "menor", "aviso")])
        self.rastreio = rel("rastreio", [ach("TITULO_DUP", "conteudo", "critico", urls=["https://x/b", "https://x/a"]),
                                         ach("H1", "conteudo", "importante", "ok"),
                                         ach("CANONICAL", "tecnico", "critico", urls=["u%d" % i for i in range(9)], esforco="alto")])

    def test_dedupe_mantem_maior_gravidade(self):
        c = seo_scale.consolidar({"sonda": self.sonda, "rastreio": self.rastreio}, {}, "https://x/")
        dup = [a for a in c["achados"] if a["id"] == "TITULO_DUP"]
        self.assertEqual(len(dup), 1)
        self.assertEqual(dup[0]["gravidade"], "critico")
        self.assertEqual(dup[0]["ferramenta"], "rastreio")
        self.assertEqual(c["dados"]["bruto"], 6)

    def test_mesmo_id_urls_diferentes_nao_deduplica(self):
        a = rel("sonda", [ach("X", urls=["a"])])
        b = rel("rastreio", [ach("X", urls=["b"])])
        self.assertEqual(len(seo_scale.consolidar({"sonda": a, "rastreio": b}, {}, "u")["achados"]), 2)

    def test_notas_e_pilares(self):
        c = seo_scale.consolidar({"sonda": self.sonda, "rastreio": self.rastreio}, {"velocidade": "x"}, "https://x/")
        # contam: SITEMAP ok(5), TITULO_DUP falha critico(5), H1 ok(3), CANONICAL falha critico(5); CACHE aviso fora
        self.assertEqual(c["placar"], {"passa": 2, "total": 4, "nota": round(100 * 8 / 18)})
        self.assertEqual(c["dados"]["por_pilar"]["conteudo"]["criticos_abertos"], 1)
        self.assertEqual(c["dados"]["por_pilar"]["tecnico"]["total"], 2)
        self.assertIsNone(c["dados"]["por_pilar"]["geo"]["nota"])
        self.assertEqual(c["ferramenta"], "seo_scale")

    def test_prioridade_e_ordem(self):
        a = ach("A", grav="critico", urls=["u"] * 9, esforco="alto")      # 5 * (1+1) / 3 = 3.3
        b = ach("B", grav="importante", urls=[], esforco="baixo")        # 3 * 1 / 1 = 3.0
        c = ach("C", grav="menor", urls=["u"] * 99, esforco="baixo")     # 1 * 3 / 1 = 3.0
        self.assertEqual(seo_scale.prioridade(a), 3.3)
        self.assertEqual(seo_scale.prioridade(b), 3.0)
        self.assertEqual(seo_scale.prioridade(c), 3.0)
        ordem = [x["id"] for x in seo_scale.backlog([b, c, a, ach("OK", estado="ok"), ach("AV", estado="aviso"),
                                                      ach("I", grav="info")])]
        self.assertEqual(ordem, ["A", "B", "C"])


class TestRelatorioEComparar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.pasta = os.path.join(self.tmp.name, "seo")
        self.addCleanup(self.tmp.cleanup)

    def _medicao(self, nome, achados_sonda, achados_rast=None):
        med = os.path.join(self.pasta, "medicoes", nome)
        os.makedirs(med)
        json.dump(rel("sonda", achados_sonda), open(os.path.join(med, "sonda.json"), "w"))
        if achados_rast is not None:
            json.dump(rel("rastreio", achados_rast), open(os.path.join(med, "rastreio.json"), "w"))
        return med

    def test_relatorio_gera_md_e_csv(self):
        self._medicao("2026-01-01", [ach("A", grav="critico", urls=["https://x/a"] * 3)])
        self._medicao("2026-02-01", [ach("B", "geo", "critico", urls=["https://x/b"]), ach("OK1", estado="ok", grav="critico")],
                      [ach("C", "conteudo", "importante", urls=["https://x/c"])])
        self.assertEqual(silencio(seo_scale.main, ["relatorio", self.pasta]), 0)  # última medição
        md = open(os.path.join(self.pasta, "00-auditoria.md"), encoding="utf-8").read()
        self.assertIn("## Nota geral", md)
        self.assertIn("O que corrigir primeiro", md)
        self.assertIn("O que não dá para prometer", md)
        self.assertIn("`B`", md)
        self.assertNotIn("`A`", md)  # medição antiga
        self.assertIn("medicoes/2026-02-01/sonda.json", md)
        linhas = list(csv.DictReader(open(os.path.join(self.pasta, "backlog.csv"), encoding="utf-8")))
        self.assertEqual([l["id"] for l in linhas], ["B", "C"])
        self.assertEqual(linhas[0]["prioridade"], str(seo_scale.prioridade(ach("B", "geo", "critico", urls=["x"]))))
        self.assertEqual(set(linhas[0]), {"id", "pilar", "gravidade", "titulo", "urls_afetadas", "esforco", "prioridade", "correcao", "ferramenta"})
        # escolher medição explícita
        self.assertEqual(silencio(seo_scale.main, ["relatorio", self.pasta, "--medicao", "2026-01-01"]), 0)
        self.assertIn("`A`", open(os.path.join(self.pasta, "00-auditoria.md"), encoding="utf-8").read())

    def test_relatorio_sem_medicao(self):
        os.makedirs(self.pasta)
        self.assertEqual(silencio(seo_scale.main, ["relatorio", self.pasta]), 1)

    def test_comparar(self):
        antes = rel("seo_scale", [ach("CORRIGIDO"), ach("REGRIDE", estado="ok"), ach("SUMIDO"), ach("FICA")])
        depois = rel("seo_scale", [ach("CORRIGIDO", estado="ok"), ach("REGRIDE"), ach("NOVO", "geo", "critico"), ach("FICA")])
        r = seo_scale.comparar_dados(antes, depois)
        self.assertEqual([a["id"] for a in r["corrigidos"]], ["CORRIGIDO"])
        self.assertEqual([a["id"] for a in r["regressoes"]], ["REGRIDE"])
        self.assertEqual([a["id"] for a in r["novos"]], ["NOVO"])
        self.assertEqual([a["id"] for a in r["sumidos"]], ["SUMIDO"])
        self.assertEqual(r["geral"], (25, 21))
        pa, pb = os.path.join(self.tmp.name, "a.json"), os.path.join(self.tmp.name, "b.json")
        json.dump(antes, open(pa, "w"))
        json.dump(depois, open(pb, "w"))
        saida = os.path.join(self.tmp.name, "cmp.md")
        self.assertEqual(silencio(seo_scale.main, ["comparar", pa, pb, "--md", saida]), 0)
        md = open(saida, encoding="utf-8").read()
        self.assertIn("Corrigidos (falha → ok): 1", md)
        self.assertIn("Regressões (ok → falha): 1", md)
        self.assertEqual(silencio(seo_scale.main, ["comparar", pa, saida]), 1)  # md não é JSON

    def test_medicao_nao_sobrescreve(self):
        m1 = seo_scale.criar_medicao(self.pasta, "2026-03-03")
        m2 = seo_scale.criar_medicao(self.pasta, "2026-03-03")
        m3 = seo_scale.criar_medicao(self.pasta, "2026-03-03")
        self.assertEqual([os.path.basename(m) for m in (m1, m2, m3)], ["2026-03-03", "2026-03-03-2", "2026-03-03-3"])
        self.assertEqual(seo_scale.medicao_mais_recente(self.pasta), "2026-03-03-3")


class TestAuditarLocal(unittest.TestCase):
    def test_auditar_so_sonda(self):
        with tempfile.TemporaryDirectory() as tmp, SitePreparado("ruim") as base:
            pasta = os.path.join(tmp, "seo")
            cod = silencio(seo_scale.main, ["auditar", base + "/", "--pasta", pasta, "--so", "sonda", "--sem-gsc", "--sem-psi"])
            self.assertEqual(cod, 0)
            self.assertTrue(os.path.exists(os.path.join(pasta, "00-auditoria.md")))
            linhas = list(csv.DictReader(open(os.path.join(pasta, "backlog.csv"), encoding="utf-8")))
            ids = [l["id"] for l in linhas]
            self.assertIn("BOT_GPTBOT", ids)
            self.assertIn("PLACEHOLDER", ids)
            meds = os.listdir(os.path.join(pasta, "medicoes"))
            self.assertEqual(len(meds), 1)
            med = os.path.join(pasta, "medicoes", meds[0])
            self.assertTrue(os.path.exists(os.path.join(med, "sonda.json")))
            self.assertTrue(os.path.exists(os.path.join(med, "logs", "sonda.log")))
            aud = json.load(open(os.path.join(med, "auditoria.json"), encoding="utf-8"))
            self.assertEqual(aud["ferramenta"], "seo_scale")
            self.assertEqual(aud["dados"]["ferramentas"], ["sonda"])
            # segunda auditoria no mesmo dia não sobrescreve
            silencio(seo_scale.main, ["auditar", base + "/", "--pasta", pasta, "--so", "sonda", "--sem-gsc"])
            self.assertEqual(len(os.listdir(os.path.join(pasta, "medicoes"))), 2)


if __name__ == "__main__":
    unittest.main()
