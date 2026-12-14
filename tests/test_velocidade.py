import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "scripts"))
from servidor_local import Servidor  # noqa: E402
import velocidade  # noqa: E402


def rodar(args):
    saida = tempfile.mktemp(suffix=".json")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        velocidade.main(args + ["--json", saida])
    with open(saida, encoding="utf-8") as fh:
        dados = json.load(fh)
    os.remove(saida)
    return dados, buf.getvalue()


def achado(rel, id):
    return next((a for a in rel["achados"] if a["id"] == id), None)


def psi_falso():
    with open(os.path.join(AQUI, "fixtures", "psi_exemplo.json"), encoding="utf-8") as fh:
        return json.load(fh)


class TestLocal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with Servidor("site_schema") as base:
            cls.rel, cls.saida = rodar([base + "/velocidade/", "--sem-psi"])

    def test_heroi_lazy(self):
        self.assertEqual(achado(self.rel, "VEL_LCP_LAZY")["estado"], "falha")

    def test_video_autoplay_e_youtube(self):
        self.assertEqual(achado(self.rel, "VEL_VIDEO_TOPO")["estado"], "falha")
        self.assertEqual(achado(self.rel, "VEL_YOUTUBE_FACADE")["estado"], "falha")

    def test_imagens_sem_dimensoes_e_fonte(self):
        self.assertEqual(achado(self.rel, "VEL_IMG_DIMENSOES")["estado"], "falha")
        self.assertEqual(achado(self.rel, "VEL_FONT_DISPLAY")["estado"], "falha")

    def test_cache_estaticos(self):
        a = achado(self.rel, "VEL_CACHE_ESTATICOS")
        self.assertEqual(a["estado"], "falha")           # o css tem max-age=60
        self.assertIn("estilo-9f8e7d6c.css", a["evidencia"])
        self.assertEqual(achado(self.rel, "VEL_CACHE_IMMUTABLE")["estado"], "aviso")

    def test_compressao_e_ttfb(self):
        self.assertEqual(achado(self.rel, "VEL_COMPRESSAO"), None)  # HTML < 2 KB: não se aplica
        d = self.rel["dados"]["urls"]
        loc = list(d.values())[0]["local"]
        self.assertGreaterEqual(len(loc["ttfb_medicoes_ms"]), 3)
        self.assertGreater(loc["peso_amostra_bytes"], 5000)

    def test_sem_psi_nao_usa_psi(self):
        self.assertFalse(self.rel["dados"]["psi_usado"])
        self.assertIsNone(achado(self.rel, "VEL_CWV_CAMPO"))


class TestPSI(unittest.TestCase):
    def test_interpretar(self):
        m = velocidade.interpretar_psi(psi_falso())
        self.assertEqual(m["campo"]["lcp"], {"p75": 4800, "categoria": "SLOW"})
        self.assertEqual(m["campo"]["cls"]["p75"], 0.05)
        self.assertEqual(m["origem"]["lcp"]["categoria"], "AVERAGE")
        self.assertEqual(m["notas"]["performance"], 42)
        self.assertEqual(m["lab"]["tbt_ms"], 750)
        self.assertEqual([o["id"] for o in m["oportunidades"]], ["unused-javascript", "uses-optimized-images"])
        self.assertIn("heroi.jpg", m["lcp_elemento"])

    def test_achados(self):
        ag = velocidade.Agregador()
        velocidade.achados_psi(ag, "https://exemplo.com.br/", "mobile", velocidade.interpretar_psi(psi_falso()))
        from comum import Relatorio
        rel = Relatorio("velocidade", "https://exemplo.com.br/", silencioso=True)
        ag.emitir(rel)
        por_id = {a["id"]: a for a in rel.achados}
        self.assertEqual((por_id["VEL_CWV_CAMPO"]["estado"], por_id["VEL_CWV_CAMPO"]["gravidade"]), ("falha", "critico"))
        for id in ("VEL_LCP_LAB", "VEL_TBT", "VEL_CLS_LAB", "VEL_SCORE"):
            self.assertEqual(por_id[id]["estado"], "falha", id)
        self.assertEqual(por_id["VEL_OP_UNUSED_JAVASCRIPT"]["gravidade"], "menor")
        self.assertIn("1200 ms", por_id["VEL_OP_UNUSED_JAVASCRIPT"]["evidencia"])
        seo = por_id["VEL_LIGHTHOUSE_SEO"]
        self.assertEqual((seo["estado"], seo["gravidade"]), ("aviso", "info"))
        self.assertIn("não prova SEO", seo["evidencia"])

    def test_sem_campo_cai_para_origem_e_depois_aviso(self):
        d = psi_falso()
        d["loadingExperience"] = {}
        m = velocidade.interpretar_psi(d)
        ag = velocidade.Agregador()
        velocidade.achados_psi(ag, "u", "mobile", m)
        self.assertIn("origem", ag.falhas["VEL_CWV_CAMPO"][0][1])
        d["originLoadingExperience"] = {}
        ag = velocidade.Agregador()
        velocidade.achados_psi(ag, "u", "mobile", velocidade.interpretar_psi(d))
        self.assertIn("VEL_SEM_CAMPO", ag.falhas)

    def test_chave_nunca_aparece(self):
        os.environ["SEO_PSI_KEY"] = "SEGREDO123"
        try:
            u = velocidade.url_psi("https://exemplo.com.br/", "mobile", velocidade.chave_psi())
            self.assertIn("SEGREDO123", u)
            self.assertNotIn("SEGREDO123", velocidade.sem_chave("falhou em " + u))
        finally:
            del os.environ["SEO_PSI_KEY"]

    def test_retry_e_falha_sem_rede(self):
        chamadas = []

        class R:
            status, texto, erro = 429, '{"error":{"message":"quota"}}', ""

        def falso(url, **k):
            chamadas.append(url)
            return R()
        dados, erro = velocidade.consultar_psi("https://exemplo.com.br/", "mobile", espera=0, buscador=falso)
        self.assertIsNone(dados)
        self.assertEqual(len(chamadas), 2)
        self.assertIn("429", erro)


if __name__ == "__main__":
    unittest.main()
