"""Testes de scripts/geo.py (iniciar, rodada e resumo) em diretório temporário."""
import contextlib, csv, io, json, os, sys, tempfile, unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "scripts"))
import geo  # noqa: E402


def rodar(*args):
    buf, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
        rc = geo.main(list(args))
    return rc, buf.getvalue()


def ler(pasta):
    with open(os.path.join(pasta, "geo", "registro.csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def gravar(pasta, linhas):
    with open(os.path.join(pasta, "geo", "registro.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=geo.CABECALHO)
        w.writeheader()
        w.writerows(linhas)


class TestGeo(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = self._tmp.name
        rc, _ = rodar("iniciar", self.pasta, "--marca", "Exemplo", "--servico", "contabilidade", "--cidade", "Campinas")
        self.assertEqual(rc, 0)

    def tearDown(self):
        self._tmp.cleanup()

    def preencher(self, data, sim_por_motor, parcial=None):
        """Marca sim/nao em toda a rodada: `sim_por_motor` = motores em que a marca aparece."""
        linhas = ler(self.pasta)
        for i, l in enumerate(linhas):
            if l["data"] != data:
                continue
            if parcial is not None and i % parcial:
                continue
            l["marca_aparece"] = "sim" if l["motor"] in sim_por_motor else "nao"
        gravar(self.pasta, linhas)

    def test_iniciar(self):
        with open(os.path.join(self.pasta, "geo", "perguntas.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        self.assertEqual(len(cfg["perguntas"]), 5)
        self.assertEqual(cfg["motores"], ["chatgpt", "gemini", "perplexity", "ai_overview"])
        self.assertIn("contabilidade em Campinas", cfg["perguntas"][0]["texto"])
        with open(os.path.join(self.pasta, "geo", "registro.csv"), encoding="utf-8") as f:
            self.assertEqual(f.readline().strip(), "data,pergunta_id,pergunta,motor,repeticao,marca_aparece,posicao,citou_junto,pagina_citada,print")

    def test_iniciar_nao_sobrescreve(self):
        rodar("iniciar", self.pasta, "--marca", "Outra", "--servico", "x", "--cidade", "y")
        with open(os.path.join(self.pasta, "geo", "perguntas.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["marca"], "Exemplo")
        rodar("iniciar", self.pasta, "--marca", "Outra", "--servico", "x", "--cidade", "y", "--forcar")
        with open(os.path.join(self.pasta, "geo", "perguntas.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["marca"], "Outra")

    def test_perguntas_de_arquivo(self):
        pasta2 = os.path.join(self.pasta, "outro")
        arq = os.path.join(self.pasta, "p.txt")
        with open(arq, "w", encoding="utf-8") as f:
            f.write("\n".join(f"Pergunta {i} sobre {{servico}}" for i in range(1, 6)))
        rc, _ = rodar("iniciar", pasta2, "--marca", "M", "--servico", "s", "--cidade", "c", "--perguntas", arq)
        self.assertEqual(rc, 0)
        with open(os.path.join(pasta2, "geo", "perguntas.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["perguntas"][0]["texto"], "Pergunta 1 sobre {servico}")
        with open(arq, "w", encoding="utf-8") as f:
            f.write("só uma\n")
        rc, _ = rodar("iniciar", os.path.join(self.pasta, "x"), "--marca", "M", "--servico", "s", "--cidade", "c", "--perguntas", arq)
        self.assertEqual(rc, 1)

    def test_rodada_60_linhas_sem_duplicar(self):
        rc, saida = rodar("rodada", self.pasta, "--data", "2026-01-10")
        self.assertEqual(rc, 0)
        self.assertEqual(len(ler(self.pasta)), 60)
        self.assertIn("60 linhas", saida)
        rodar("rodada", self.pasta, "--data", "2026-01-10")
        self.assertEqual(len(ler(self.pasta)), 60)
        rodar("rodada", self.pasta, "--data", "2026-02-10")
        self.assertEqual(len(ler(self.pasta)), 120)
        rc, _ = rodar("rodada", self.pasta, "--data", "10/01/2026")
        self.assertEqual(rc, 1)

    def test_resumo_zero_e_incompleta(self):
        rodar("rodada", self.pasta, "--data", "2026-01-10")
        self.preencher("2026-01-10", [], parcial=2)  # metade respondida, tudo "nao"
        md = os.path.join(self.pasta, "r.md")
        js = os.path.join(self.pasta, "r.json")
        rc, _ = rodar("resumo", self.pasta, "--md", md, "--json", js)
        self.assertEqual(rc, 0)
        with open(js, encoding="utf-8") as f:
            j = json.load(f)
        ids = {a["id"]: a for a in j["achados"]}
        self.assertEqual(ids["GEO_PRESENCA_ZERO"]["pilar"], "geo")
        self.assertEqual(ids["GEO_PRESENCA_ZERO"]["gravidade"], "importante")
        self.assertEqual(ids["GEO_PRESENCA_ZERO"]["estado"], "aviso")
        self.assertIn("GEO_RODADA_INCOMPLETA", ids)
        self.assertNotIn("GEO_QUEDA", ids)
        with open(md, encoding="utf-8") as f:
            self.assertIn("linha de base", f.read())

    def test_resumo_calculo_e_tendencia(self):
        rodar("rodada", self.pasta, "--data", "2026-01-10")
        rodar("rodada", self.pasta, "--data", "2026-02-10")
        self.preencher("2026-01-10", ["chatgpt", "gemini"])      # 50%
        self.preencher("2026-02-10", ["chatgpt"])                # 25%
        res = geo.calcular(ler(self.pasta))
        r1 = res["rodadas"]["2026-01-10"]
        self.assertEqual((r1["respondidas"], r1["aparece"], r1["taxa"]), (60, 30, 0.5))
        self.assertTrue(r1["completa"])
        self.assertEqual(r1["motores"]["chatgpt"]["P1"], {"respondidas": 3, "aparece": 3})
        self.assertEqual(r1["motores"]["perplexity"]["P1"]["aparece"], 0)
        self.assertEqual(res["tendencia"]["diferenca_pontos"], -25.0)
        md = os.path.join(self.pasta, "r.md")
        js = os.path.join(self.pasta, "r.json")
        rodar("resumo", self.pasta, "--md", md, "--json", js)
        with open(js, encoding="utf-8") as f:
            ids = {a["id"]: a for a in json.load(f)["achados"]}
        self.assertEqual(ids["GEO_QUEDA"]["estado"], "aviso")
        self.assertNotIn("GEO_RODADA_INCOMPLETA", ids)
        with open(md, encoding="utf-8") as f:
            txt = f.read()
        self.assertIn("3 de 3", txt)
        self.assertIn("Tendência, nunca prova", txt)

    def test_resumo_sem_registro(self):
        rc, _ = rodar("resumo", os.path.join(self.pasta, "nao-existe"))
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
