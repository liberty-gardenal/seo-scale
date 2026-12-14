"""Testes de scripts/oportunidades.py e das partes puras de scripts/gsc.py (sem rede)."""
import json, os, sys, tempfile, unittest
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import oportunidades as op  # noqa: E402
import gsc  # noqa: E402

FIXTURE = os.path.join(RAIZ, "tests", "fixtures", "gsc_exemplo.json")


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(FIXTURE, encoding="utf-8") as f:
            cls.dados = json.load(f)
        cls.rel = op.analisar(cls.dados, pais="bra")
        cls.por_id = {a["id"]: a for a in cls.rel.achados}


class TestAnalises(Base):
    def test_a_marca_e_anonimas(self):
        m = self.rel.dados["marca"]
        self.assertEqual(m["cliques_marca"], 80)
        self.assertEqual(m["cliques_nao_marca"], 44)
        self.assertEqual(m["cliques_anonimos"], 76)
        self.assertIn("anônimas", self.por_id["MARCA_NAO_MARCA"]["evidencia"])
        self.assertEqual(self.por_id["DEPENDENCIA_MARCA"]["estado"], "ok")  # 64% de marca, abaixo de 70%

    def test_b_zona_de_ataque(self):
        nomes = [z["consulta"] for z in self.rel.dados["zona_ataque"]]
        self.assertEqual(set(nomes), {"abrir empresa em sao paulo", "contabilidade para clinicas"})
        self.assertNotIn("contador online", nomes)  # só 30 impressões
        pot = [z["cliques_potenciais"] for z in self.rel.dados["zona_ataque"]]
        self.assertEqual(pot, sorted(pot, reverse=True))

    def test_c_lacuna_ctr(self):
        paginas = [x["pagina"] for x in self.rel.dados["lacuna_ctr_paginas"]]
        self.assertEqual(paginas[0], "https://exemplo.com.br/servicos/contabilidade/")
        consultas = [x["consulta"] for x in self.rel.dados["lacuna_ctr_consultas"]]
        self.assertIn("quanto custa contador", consultas)
        self.assertNotIn("contador mei", consultas)       # CTR acima do esperado
        self.assertNotIn("planejamento tributario", consultas)  # CTR 4,2% vs 5% esperado
        self.assertIn("tela de resultados", self.por_id["LACUNA_CTR"]["evidencia"])

    def test_curva_interpola(self):
        self.assertAlmostEqual(op.ctr_esperado(1), 0.25)
        self.assertAlmostEqual(op.ctr_esperado(2.5), (0.13 + 0.09) / 2)
        self.assertAlmostEqual(op.ctr_esperado(0.5), 0.25)
        self.assertLess(op.ctr_esperado(30), op.ctr_esperado(10))

    def test_d_canibalizacao(self):
        c = self.rel.dados["canibalizacao"]
        self.assertEqual([x["consulta"] for x in c], ["planejamento tributario"])
        self.assertEqual(len(c[0]["paginas"]), 2)
        self.assertEqual(self.por_id["CANIBALIZACAO"]["estado"], "falha")

    def test_e_zero_clique_e_decaimento(self):
        zero = [z["pagina"] for z in self.rel.dados["zero_clique"]]
        self.assertIn("https://exemplo.com.br/blog/abrir-empresa/", zero)
        dec = self.rel.dados["decaimento"]
        self.assertEqual([d["pagina"] for d in dec], ["https://exemplo.com.br/blog/mei/"])
        self.assertEqual(self.por_id["DECAIMENTO"]["gravidade"], "importante")
        # a página "pequena" tinha só 10 cliques antes: abaixo do mínimo
        self.assertNotIn("https://exemplo.com.br/blog/pequena/", [d["pagina"] for d in dec])

    def test_f_ascensao(self):
        asc = [x["consulta"] for x in self.rel.dados["ascensao"]]
        self.assertEqual(asc, ["reforma tributaria contabilidade"])

    def test_g_hosts(self):
        a = self.por_id["HOST_NAO_CANONICO"]
        self.assertEqual((a["pilar"], a["gravidade"], a["estado"]), ("tecnico", "importante", "falha"))
        self.assertIn("https://www.exemplo.com.br/servicos/", a["urls"])
        self.assertIn("http://exemplo.com.br/contato", a["urls"])

    def test_h_parametro_e_placeholder(self):
        self.assertEqual(self.rel.dados["urls_com_parametro"], ["https://exemplo.com.br/?utm_source=teste"])
        self.assertEqual(self.rel.dados["urls_placeholder"], ["https://exemplo.com.br/teste-orcamento/"])
        self.assertEqual(self.por_id["URL_PARAMETRO"]["pilar"], "tecnico")

    def test_i_mercado(self):
        a = self.por_id["MERCADO_ERRADO"]
        self.assertEqual(a["estado"], "aviso")
        self.assertIn("prt", a["evidencia"])
        ok = op.analisar(self.dados, pais="prt")
        self.assertEqual({x["id"]: x for x in ok.achados}["MERCADO_ERRADO"]["estado"], "ok")

    def test_top10_e_md(self):
        top = self.rel.dados["top10"]
        self.assertTrue(0 < len(top) <= 10)
        pot = [o["cliques_potenciais"] for o in top]
        self.assertEqual(pot, sorted(pot, reverse=True))
        md = op.montar_md(self.rel)
        for trecho in ("## Top 10 oportunidades", "## Limitações", "causa provável", "esforço", "estimativa"):
            self.assertIn(trecho, md)

    def test_contrato_json(self):
        j = self.rel.json()
        for k in ("ferramenta", "alvo", "placar", "achados", "dados"):
            self.assertIn(k, j)
        self.assertEqual(j["alvo"], "sc-domain:exemplo.com.br")

    def test_sem_chaves_novas_pula_analises(self):
        antigo = {k: v for k, v in self.dados.items()
                  if k in ("propriedade", "consultas_90d", "paginas_90d", "total_90d", "marca_termos")}
        rel = op.analisar(antigo)
        self.assertTrue(any("canibalização" in p for p in rel.dados["analises_puladas"]))
        self.assertIn("Limitações", op.montar_md(rel))


class TestCsv(unittest.TestCase):
    def test_num_brasileiro(self):
        self.assertEqual(op.num("1.110"), 1110)
        self.assertEqual(op.num("8,9"), 8.9)
        self.assertAlmostEqual(op.num("1,23%"), 1.23)
        self.assertEqual(op.num("275 mil"), 275000)

    def _escrever(self, pasta, nome, texto):
        p = os.path.join(pasta, nome)
        with open(p, "w", encoding="utf-8-sig") as f:
            f.write(texto)
        return p

    def test_csv_portugues_e_ingles(self):
        with tempfile.TemporaryDirectory() as d:
            pt = self._escrever(d, "Consultas.csv",
                                "Consultas principais,Cliques,Impressões,CTR,Posição\n"
                                "contador online,12,\"1.234\",\"0,97%\",\"9,5\"\n"
                                "exemplo contabilidade,80,100,80%,\"1,2\"\n")
            linhas = op.ler_csv(pt)
            self.assertEqual(linhas[0]["keys"], ["contador online"])
            self.assertEqual(linhas[0]["impressions"], 1234)
            self.assertEqual(linhas[0]["position"], 9.5)
            en = self._escrever(d, "Pages.csv", "Top pages,Clicks,Impressions,CTR,Position\n"
                                                "https://exemplo.com.br/a,3,400,0.75%,4.2\n")
            self.assertEqual(op.ler_csv(en)[0]["clicks"], 3)

    def test_fluxo_cli_com_csv(self):
        with tempfile.TemporaryDirectory() as d:
            c = self._escrever(d, "Consultas.csv", "Consultas principais,Cliques,Impressões,CTR,Posição\n"
                                                   "abrir empresa,2,\"1.500\",\"0,13%\",\"11,0\"\n"
                                                   "exemplo contabilidade,50,80,\"62,5%\",\"1,0\"\n")
            p = self._escrever(d, "Paginas.csv", "Páginas principais,Cliques,Impressões,CTR,Posição\n"
                                                 "https://exemplo.com.br/,60,2000,\"3%\",\"5,0\"\n")
            md, js = os.path.join(d, "o.md"), os.path.join(d, "o.json")
            rc = op.main(["--csv-consultas", c, "--csv-paginas", p, "--marca", "exemplo", "--md", md, "--json", js])
            self.assertEqual(rc, 0)
            with open(js, encoding="utf-8") as f:
                j = json.load(f)
            self.assertEqual(j["dados"]["marca"]["cliques_marca"], 50)
            self.assertEqual(j["dados"]["marca"]["cliques_anonimos"], 8)  # 60 - (2 + 50)
            self.assertEqual(j["dados"]["zona_ataque"][0]["consulta"], "abrir empresa")
            with open(md, encoding="utf-8") as f:
                self.assertIn("Top 10 oportunidades", f.read())


class TestGscPuro(unittest.TestCase):
    def test_caminho_token(self):
        with tempfile.TemporaryDirectory() as d:
            novo, antigo = os.path.join(d, "novo.json"), os.path.join(d, "antigo.json")
            with mock.patch.object(gsc, "TOKEN_PADRAO", novo), mock.patch.object(gsc, "TOKEN_ANTIGO", antigo):
                with mock.patch.dict(os.environ, {}, clear=False):
                    os.environ.pop("SEO_TOKEN_FILE", None)
                    self.assertEqual(gsc.caminho_token(), novo)            # nenhum existe
                    open(antigo, "w").close()
                    self.assertEqual(gsc.caminho_token(), antigo)          # só o antigo existe
                    open(novo, "w").close()
                    self.assertEqual(gsc.caminho_token(), novo)            # o novo ganha
                with mock.patch.dict(os.environ, {"SEO_TOKEN_FILE": "/tmp/x.json"}):
                    self.assertEqual(gsc.caminho_token(), "/tmp/x.json")   # env tem prioridade

    def test_padrao_novo(self):
        self.assertIn("seo-scale", gsc.TOKEN_PADRAO)


if __name__ == "__main__":
    unittest.main()
