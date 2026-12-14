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
import schema  # noqa: E402


def rodar(args):
    saida = tempfile.mktemp(suffix=".json")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        schema.main(args + ["--json", saida])
    with open(saida, encoding="utf-8") as fh:
        dados = json.load(fh)
    os.remove(saida)
    return dados, buf.getvalue()


def achado(rel, id):
    return next((a for a in rel["achados"] if a["id"] == id), None)


class TestSchema(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with Servidor("site_schema") as base:
            cls.base = base
            cls.rel, cls.saida = rodar([base + "/", "--urls", base + "/servico/", base + "/faq/", base + "/blog/post/"])

    def test_sintaxe_quebrada(self):
        a = achado(self.rel, "SCHEMA_SINTAXE")
        self.assertEqual((a["estado"], a["gravidade"]), ("falha", "critico"))
        self.assertTrue(any(u.endswith("/servico/") for u in a["urls"]))

    def test_home_com_jsonld(self):
        self.assertEqual(achado(self.rel, "SCHEMA_HOME_AUSENTE")["estado"], "ok")

    def test_telefone_diferente_do_visivel(self):
        a = achado(self.rel, "SCHEMA_TELEFONE_VISIVEL")
        self.assertEqual(a["estado"], "falha")

    def test_faq_fora_do_texto(self):
        a = achado(self.rel, "SCHEMA_FAQ_VISIVEL")
        self.assertEqual(a["estado"], "falha")
        self.assertIn("domingos", a["evidencia"])

    def test_breadcrumb_so_nas_internas_sem_ele(self):
        a = achado(self.rel, "SCHEMA_BREADCRUMB")
        self.assertEqual(a["estado"], "falha")
        self.assertFalse(any(u.endswith("/faq/") for u in a["urls"]))
        self.assertTrue(any(u.endswith("/blog/post/") for u in a["urls"]))

    def test_tipo_grafado_errado(self):
        a = achado(self.rel, "SCHEMA_TIPO_INVALIDO")
        self.assertEqual(a["estado"], "falha")
        self.assertIn("LocalBusiness", a["evidencia"])

    def test_id_diferente_por_pagina(self):
        self.assertEqual(achado(self.rel, "SCHEMA_ID_CONSISTENTE")["estado"], "falha")

    def test_artigo_data_fora_do_iso_e_url_relativa(self):
        self.assertEqual(achado(self.rel, "SCHEMA_ARTIGO")["estado"], "falha")
        self.assertEqual(achado(self.rel, "SCHEMA_URL_RELATIVA")["estado"], "falha")

    def test_avisos_informativos(self):
        self.assertEqual(achado(self.rel, "SCHEMA_SEARCHACTION")["estado"], "aviso")
        faq = achado(self.rel, "SCHEMA_FAQ_RICH")
        self.assertEqual((faq["estado"], faq["gravidade"]), ("aviso", "info"))

    def test_pessoa_ligada_e_entidade_ok(self):
        self.assertEqual(achado(self.rel, "SCHEMA_PERSON_ID")["estado"], "ok")
        self.assertEqual(achado(self.rel, "SCHEMA_ID_FIXO")["estado"], "ok")
        self.assertEqual(achado(self.rel, "SCHEMA_SAMEAS")["estado"], "falha")   # /faq/ sem sameAs

    def test_dados_por_pagina(self):
        paginas = self.rel["dados"]["paginas"]
        self.assertEqual(len(paginas), 4)
        home = paginas[0]
        self.assertIn("Dentist", home["tipos"])
        self.assertIn("https://exemplo.com.br/#empresa", home["ids"])

    def test_home_sem_jsonld(self):
        with Servidor("site_schema") as base:
            rel, _ = rodar([base + "/sem-schema/", "--urls"])
        a = achado(rel, "SCHEMA_HOME_AUSENTE")
        self.assertEqual((a["estado"], a["gravidade"]), ("falha", "importante"))


class TestFuncoes(unittest.TestCase):
    def test_datas_iso(self):
        for ok in ("2025-12-14", "2025-12-14T10:00:00-03:00", "2025-12-14T10:00:00Z"):
            self.assertTrue(schema.data_iso_valida(ok), ok)
        for ruim in ("14/12/2025", "2025-13-40", "2025-12-14 10:00", ""):
            self.assertFalse(schema.data_iso_valida(ruim), ruim)

    def test_telefone(self):
        self.assertTrue(schema.mesmo_telefone("+55 (11) 99999-1111", "11999991111"))
        self.assertFalse(schema.mesmo_telefone("(11) 3333-4444", "(11) 99999-1111"))

    def test_obrigatorios_produto(self):
        v = schema.validar_no({"@type": "Product", "name": "X", "offers": {"@type": "Offer", "price": "10"}}, True)
        self.assertTrue(any("priceCurrency" in x for x in v["obrigatorias"]))


if __name__ == "__main__":
    unittest.main()
