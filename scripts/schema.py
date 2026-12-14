#!/usr/bin/env python3
"""Dados estruturados (pilares Técnico, GEO, Autoridade e Conteúdo).

Lê o JSON-LD de uma amostra de páginas (HTML cru, como o Google e as IAs leem), valida cada tipo
contra a documentação de dados estruturados do Google Search (estado de 2025-2026) e aplica as regras
do método: entidade com @id fixo e igual em todas as páginas, sameAs, telefone igual ao visível,
FAQ que existe no texto da página, BreadcrumbList nas internas, datas ISO.

Uso:
  python3 schema.py https://dominio.com.br [--urls U1 U2 ...] [--max-paginas 25] [--json saida.json]

Sem --urls: home + até N URLs do sitemap (amostra variada, alternando as seções do site).
Só faz GET público; não altera nada no site.

Fatos que o script respeita (não prometa resultado rico):
- FAQ rich result só aparece para sites de governo e saúde com autoridade (desde 2023); FAQPage
  continua útil para entendimento e para IA, mas não é promessa de resultado rico.
- HowTo foi descontinuado como resultado rico.
- Sitelinks searchbox (SearchAction em WebSite) foi descontinuado em 2024: aviso informativo.
- Avaliação "self-serving" (AggregateRating de LocalBusiness/Organization sobre si mesma) não gera estrela.
"""
import argparse
import difflib
import html as htmlmod
import os
import re
import sys
import unicodedata
from datetime import datetime
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import (Relatorio, analisar_html, buscar, eh_estatico, ler_robots, ler_sitemap,  # noqa: E402
                   mesmo_site, normalizar_alvo, normalizar_url, tipos_jsonld, utf8)

# ---------------------------------------------------------------- tabelas de regras

# Subtipos de LocalBusiness mais comuns (todos usam as regras de LocalBusiness).
LOCAIS = set("""LocalBusiness Dentist MedicalClinic MedicalBusiness Physician Hospital Pharmacy Optician
LegalService Attorney Notary Restaurant FoodEstablishment CafeOrCoffeeShop Bakery BarOrPub FastFoodRestaurant
IceCreamShop Store AutoPartsStore BikeStore BookStore ClothingStore ComputerStore ElectronicsStore
Florist FurnitureStore GardenStore GroceryStore HardwareStore HobbyShop HomeGoodsStore JewelryStore
LiquorStore MensClothingStore MobilePhoneStore PetStore ShoeStore SportingGoodsStore ToyStore
AutomotiveBusiness AutoRepair AutoDealer AutoBodyShop AutoWash GasStation MotorcycleDealer
HomeAndConstructionBusiness Electrician Plumber RoofingContractor GeneralContractor HVACBusiness
Locksmith MovingCompany HousePainter ProfessionalService AccountingService FinancialService BankOrCreditUnion
InsuranceAgency RealEstateAgent TravelAgency EmploymentAgency HealthAndBeautyBusiness BeautySalon HairSalon
NailSalon DaySpa HealthClub TattooParlor SportsActivityLocation GolfCourse SkiResort ExerciseGym
LodgingBusiness Hotel Motel Hostel BedAndBreakfast Resort ChildCare EntertainmentBusiness AmusementPark
NightClub MovieTheater SelfStorage VeterinaryCare AnimalShelter DryCleaningOrLaundry RecyclingCenter
Library School""".split())

ORGS = set("""Organization Corporation NGO EducationalOrganization CollegeOrUniversity Airline
GovernmentOrganization MedicalOrganization PerformingGroup SportsOrganization SportsTeam
NewsMediaOrganization OnlineBusiness OnlineStore Consortium LibrarySystem""".split())

ARTIGOS = {"Article", "BlogPosting", "NewsArticle", "TechArticle", "Report", "SocialMediaPosting"}

# categoria -> (obrigatórias, recomendadas). "a|b" = basta uma das duas.
# Segue a documentação do Google Search (dados estruturados) e o método do SEO Scale.
REGRAS = {
    "Organization": (["name"], ["url", "logo", "sameAs", "contactPoint", "address", "alternateName"]),
    "LocalBusiness": (["name", "address"], ["telephone", "url", "image", "geo", "openingHoursSpecification|openingHours",
                                            "priceRange", "sameAs", "logo"]),
    "Person": (["name"], ["url", "image", "jobTitle", "sameAs"]),
    "WebSite": (["url"], ["name", "alternateName", "publisher", "inLanguage"]),
    "WebPage": ([], ["name", "url", "description", "isPartOf", "inLanguage"]),
    "Service": (["name"], ["provider", "areaServed", "description", "serviceType", "url"]),
    "Product": (["name", "offers|review|aggregateRating"], ["image", "description", "sku", "brand", "gtin|gtin13|mpn"]),
    "Article": (["headline", "image", "datePublished", "author"], ["dateModified", "publisher", "description"]),
    "BreadcrumbList": (["itemListElement"], []),
    "FAQPage": (["mainEntity"], []),
    "Event": (["name", "startDate", "location"], ["endDate", "description", "image", "offers", "eventStatus", "organizer"]),
    "Course": (["name", "description"], ["provider", "offers", "hasCourseInstance"]),
    "VideoObject": (["name", "thumbnailUrl", "uploadDate"], ["description", "contentUrl|embedUrl", "duration"]),
    "Review": (["author", "reviewRating"], ["datePublished", "reviewBody"]),
    "AggregateRating": (["ratingValue", "reviewCount|ratingCount"], ["bestRating", "worstRating"]),
    "JobPosting": (["title", "description", "datePosted", "hiringOrganization", "jobLocation|applicantLocationRequirements"],
                   ["validThrough", "baseSalary", "employmentType", "identifier"]),
    "Recipe": (["name", "image"], ["author", "datePublished", "description", "recipeIngredient", "recipeInstructions",
                                   "aggregateRating", "prepTime", "cookTime", "nutrition"]),
    "SoftwareApplication": (["name", "offers"], ["applicationCategory", "operatingSystem", "aggregateRating|review"]),
}

# Outros tipos legítimos do schema.org que aparecem aninhados (não geram aviso de "desconhecido").
OUTROS_CONHECIDOS = set("""PostalAddress GeoCoordinates GeoShape ContactPoint OpeningHoursSpecification Offer AggregateOffer
Rating ListItem Question Answer ImageObject Brand Place Thing CreativeWork MedicalWebPage AboutPage ContactPage
CollectionPage ItemPage ProfilePage CheckoutPage FAQPage SearchAction EntryPoint PropertyValue QuantitativeValue
MonetaryAmount PriceSpecification UnitPriceSpecification Country State City AdministrativeArea
ProductGroup ProductModel Demand ItemList HowTo HowToStep HowToSection HowToSupply HowToTool Quiz
Clip Episode PodcastSeries PodcastEpisode Book Movie Dataset Offer EducationalOccupationalProgram
CourseInstance Schedule Language Audience PeopleAudience Duration NutritionInformation HowToDirection
VirtualLocation EventVenue MedicalCondition MedicalProcedure MedicalSpecialty ServiceChannel
OfferCatalog Occupation Role OrganizationRole EmployeeRole WebApplication MobileApplication VideoGame
SiteNavigationElement WPHeader WPFooter WPSideBar WebPageElement DigitalDocument MediaObject AudioObject
MerchantReturnPolicy OfferShippingDetails ShippingDeliveryTime DefinedRegion DeliveryTimeSettings
ClaimReview Comment Message ReviewNewsArticle LiveBlogPosting DiscussionForumPosting
PostalCodeRangeSpecification ShippingService Date DateTime Number Text Time URL Boolean""".split())

CONHECIDOS = LOCAIS | ORGS | ARTIGOS | set(REGRAS) | OUTROS_CONHECIDOS

# Metadados dos achados: id -> (pilar, gravidade, título, correção, esforço, modo)
# modo: "nota" entra na nota; "aviso" só aparece como aviso quando falha; "info" é sempre aviso informativo.
META = {
    "SCHEMA_HOME_AUSENTE": ("tecnico", "importante", "JSON-LD presente na home",
                            "Publicar JSON-LD de Organization/LocalBusiness na home (ver templates/schema).", "baixo", "nota"),
    "SCHEMA_SINTAXE": ("tecnico", "critico", "JSON-LD sem erro de sintaxe",
                       "Corrigir o JSON (vírgula sobrando, aspas, bloco cortado); JSON-LD inválido é ignorado inteiro.", "baixo", "nota"),
    "SCHEMA_ENTIDADE_AUSENTE": ("geo", "importante", "Entidade principal (Organization/LocalBusiness) declarada na home",
                                "Declarar a empresa como Organization ou LocalBusiness com @id fixo.", "baixo", "nota"),
    "SCHEMA_ID_FIXO": ("geo", "importante", "Entidade principal com @id fixo e absoluto",
                       "Usar @id absoluto e estável, ex.: https://dominio/#empresa.", "baixo", "nota"),
    "SCHEMA_ID_CONSISTENTE": ("geo", "importante", "Mesmo @id da entidade em todas as páginas",
                              "Usar o mesmo @id da empresa em todas as páginas (um @id por página quebra a entidade).", "baixo", "nota"),
    "SCHEMA_SAMEAS": ("geo", "menor", "sameAs com os perfis oficiais da entidade",
                      "Listar em sameAs Perfil do Google, Instagram, LinkedIn, etc.", "baixo", "nota"),
    "SCHEMA_NOME_URL_LOGO": ("geo", "importante", "Entidade com name, url e logo",
                             "Preencher name, url (absoluta) e logo (URL de imagem).", "baixo", "nota"),
    "SCHEMA_LOCAL_CONTATO": ("autoridade", "importante", "LocalBusiness com address e telephone",
                             "Incluir address (PostalAddress) e telephone; sem endereço real, use Organization.", "baixo", "nota"),
    "SCHEMA_TELEFONE_VISIVEL": ("autoridade", "importante", "Telefone do schema igual ao telefone visível na página",
                                "Alinhar o telephone do JSON-LD com o telefone que aparece no texto e nos links tel:.", "baixo", "nota"),
    "SCHEMA_HASMAP": ("autoridade", "menor", "hasMap ou link para o Perfil do Google",
                      "Adicionar hasMap (URL do Google Maps) ou o Perfil do Google em sameAs.", "baixo", "nota"),
    "SCHEMA_PERSON_ID": ("geo", "menor", "Person do fundador/profissional ligada por @id",
                         "Criar Person com @id e ligar à entidade (founder/employee) pelo @id.", "baixo", "nota"),
    "SCHEMA_BREADCRUMB": ("conteudo", "menor", "BreadcrumbList nas páginas internas",
                          "Adicionar BreadcrumbList com position, name e item.", "baixo", "nota"),
    "SCHEMA_ARTIGO": ("conteudo", "menor", "Article com author e datas ISO 8601 válidas",
                      "Informar author (name/url) e datePublished/dateModified no formato AAAA-MM-DD ou AAAA-MM-DDThh:mm:ss±hh:mm.", "baixo", "nota"),
    "SCHEMA_FAQ_VISIVEL": ("geo", "importante", "Perguntas do FAQPage aparecem no texto visível",
                           "Gerar o FAQPage a partir do texto visível; schema de conteúdo que não está na página é risco.", "baixo", "nota"),
    "SCHEMA_OBRIGATORIOS": ("tecnico", "importante", "Propriedades obrigatórias presentes em cada tipo",
                            "Preencher as propriedades obrigatórias do tipo (documentação de dados estruturados do Google).", "baixo", "nota"),
    "SCHEMA_TIPO_INVALIDO": ("tecnico", "importante", "Tipos @type existem no schema.org (grafia correta)",
                             "Corrigir a grafia do @type (diferencia maiúsculas: LocalBusiness, não Localbusiness).", "baixo", "nota"),
    "SCHEMA_URL_RELATIVA": ("tecnico", "menor", "url, @id e image absolutos",
                            "Usar URLs absolutas (https://...) em url, @id, image e logo.", "baixo", "nota"),
    "SCHEMA_RECOMENDADOS": ("tecnico", "menor", "Propriedades recomendadas presentes",
                            "Preencher as propriedades recomendadas que fizerem sentido para o negócio.", "baixo", "aviso"),
    "SCHEMA_AUTOAVALIACAO": ("tecnico", "menor", "Avaliação 'self-serving' (negócio avaliando a si mesmo)",
                             "AggregateRating de LocalBusiness/Organization sobre si mesma não gera estrela; remova ou use só para exibir.", "baixo", "aviso"),
    "SCHEMA_HOWTO": ("tecnico", "info", "HowTo foi descontinuado como resultado rico",
                     "Pode manter por semântica, mas não conte com resultado rico.", "baixo", "info"),
    "SCHEMA_SEARCHACTION": ("tecnico", "info", "SearchAction em WebSite: sitelinks searchbox descontinuado em 2024",
                            "Não gera mais caixa de busca nos resultados; pode remover.", "baixo", "info"),
    "SCHEMA_FAQ_RICH": ("geo", "info", "FAQPage presente: resultado rico só para governo/saúde com autoridade",
                        "Mantenha pelo entendimento e pelas IAs, mas não prometa resultado rico no Google.", "baixo", "info"),
}

RE_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$")
PERFIL_GOOGLE = ("google.com/maps", "maps.app.goo.gl", "g.page", "business.google.com", "share.google",
                 "goo.gl/maps", "maps.google.")


# ---------------------------------------------------------------- utilitários

def vazio(v):
    return v is None or v == "" or v == [] or v == {}


def tem(no, chave):
    return any(not vazio(no.get(k)) for k in chave.split("|"))


def lista(v):
    if v is None:
        return []
    return v if isinstance(v, list) else [v]


def tipos_do_no(no):
    """Lista de @type normalizados (sem prefixo schema.org)."""
    saida = []
    for t in lista(no.get("@type")):
        if isinstance(t, str):
            t = re.sub(r"^(https?://schema\.org/|schema:)", "", t.strip())
            saida.append(t)
    return saida


def categoria(tipo):
    if tipo in LOCAIS:
        return "LocalBusiness"
    if tipo in ORGS:
        return "Organization"
    if tipo in ARTIGOS:
        return "Article"
    return tipo


def texto_de(v):
    """Valor textual de uma propriedade que pode ser str ou objeto com name."""
    if isinstance(v, str):
        return v
    if isinstance(v, dict):
        return str(v.get("name") or "")
    return ""


def topo(objs):
    """Nós de primeiro nível (incluindo os do @graph); os aninhados ficam de fora."""
    saida = []

    def v(o):
        if isinstance(o, list):
            for x in o:
                v(x)
        elif isinstance(o, dict):
            if "@graph" in o:
                v(o["@graph"])
            if "@type" in o:
                saida.append(o)
    v(objs)
    return saida


def referencias(objs):
    """Conjunto de @id usados como referência pura ({"@id": "..."} sem mais nada)."""
    refs = set()

    def v(o):
        if isinstance(o, list):
            for x in o:
                v(x)
        elif isinstance(o, dict):
            if len(o) == 1 and isinstance(o.get("@id"), str):
                refs.add(o["@id"])
            for x in o.values():
                if isinstance(x, (dict, list)):
                    v(x)
    v(objs)
    return refs


def data_iso_valida(s):
    if not isinstance(s, str) or not RE_ISO.match(s.strip()):
        return False
    try:
        datetime.strptime(s.strip()[:10], "%Y-%m-%d")
    except ValueError:
        return False
    return True


def eh_relativa(v):
    return isinstance(v, str) and v.strip() != "" and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", v.strip())


def norm_txt(s):
    s = htmlmod.unescape(re.sub(r"<[^>]+>", " ", str(s)))
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def texto_visivel(html):
    t = re.sub(r"(?is)<(script|style|noscript|template|svg)\b.*?</\1\s*>", " ", html or "")
    t = re.sub(r"(?s)<!--.*?-->", " ", t)
    t = re.sub(r"<[^>]+>", " ", t)
    return htmlmod.unescape(t)


def digitos_telefone(s):
    d = re.sub(r"\D", "", str(s))
    if d.startswith("00"):
        d = d[2:]
    if d.startswith("55") and len(d) >= 12:
        d = d[2:]
    return d.lstrip("0")


def telefones_visiveis(html):
    """Conjunto de telefones (só dígitos normalizados) vistos no texto e em links tel:."""
    achados = set()
    for m in re.finditer(r"""href\s*=\s*["']tel:([^"']+)""", html or "", re.I):
        d = digitos_telefone(htmlmod.unescape(m.group(1)))
        if len(d) >= 8:
            achados.add(d)
    for m in re.finditer(r"\+?\d[\d\s().-]{6,18}\d", texto_visivel(html)):
        bruto = m.group(0)
        d = digitos_telefone(bruto)
        if 10 <= len(d) <= 13 or (8 <= len(d) <= 9 and re.search(r"\d{4,5}[-\s.]\d{4}$", bruto)):
            achados.add(d)
    return achados


def mesmo_telefone(a, b):
    a, b = digitos_telefone(a), digitos_telefone(b)
    return len(a) >= 8 and len(b) >= 8 and a[-8:] == b[-8:]


# ---------------------------------------------------------------- validação de nós

def extras(cat, no, eh_topo):
    """Checagens profundas por tipo. -> (obrigatórias faltando, recomendadas faltando)."""
    obr, rec = [], []
    if cat == "Product":
        for o in [o for o in lista(no.get("offers")) if isinstance(o, dict)]:
            spec = isinstance(o.get("priceSpecification"), (dict, list))
            if "AggregateOffer" in tipos_do_no(o):
                if vazio(o.get("lowPrice")) and vazio(o.get("price")):
                    obr.append("offers.lowPrice")
            else:
                if vazio(o.get("price")) and not spec:
                    obr.append("offers.price")
                if vazio(o.get("priceCurrency")) and not spec:
                    obr.append("offers.priceCurrency")
                if vazio(o.get("availability")):
                    rec.append("offers.availability")
    elif cat == "BreadcrumbList":
        itens = [i for i in lista(no.get("itemListElement")) if isinstance(i, dict)]
        for n, i in enumerate(itens):
            item = i.get("item")
            nome = i.get("name") or (item.get("name") if isinstance(item, dict) else None)
            if vazio(i.get("position")):
                obr.append("itemListElement.position")
            if vazio(nome):
                obr.append("itemListElement.name")
            if vazio(item) and n < len(itens) - 1:
                obr.append("itemListElement.item")
        if not itens and not vazio(no.get("itemListElement")):
            obr.append("itemListElement (formato)")
    elif cat == "FAQPage":
        for q in lista(no.get("mainEntity")):
            if not isinstance(q, dict):
                continue
            if vazio(q.get("name")):
                obr.append("Question.name")
            resp = q.get("acceptedAnswer")
            if not isinstance(resp, dict) or vazio(resp.get("text")):
                obr.append("acceptedAnswer.text")
    elif cat == "Article":
        autores = [a for a in lista(no.get("author")) if a is not None]
        for a in autores:
            if not texto_de(a):
                obr.append("author.name")
            if isinstance(a, dict) and vazio(a.get("url")) and vazio(a.get("@id")):
                rec.append("author.url")
            if isinstance(a, str):
                rec.append("author.url")
    elif cat in ("Review", "AggregateRating") and eh_topo and vazio(no.get("itemReviewed")):
        obr.append("itemReviewed")
    elif cat == "Review":
        r = no.get("reviewRating")
        if isinstance(r, dict) and vazio(r.get("ratingValue")):
            obr.append("reviewRating.ratingValue")
    return obr, rec


def validar_no(no, eh_topo):
    """-> dict com tipos, obrigatórias/recomendadas faltando, tipos inválidos e avisos."""
    res = {"obrigatorias": [], "recomendadas": [], "invalidos": [], "desconhecidos": []}
    for t in tipos_do_no(no):
        if t not in CONHECIDOS:
            baixo = {c.lower(): c for c in CONHECIDOS}
            sug = baixo.get(t.lower()) or (difflib.get_close_matches(t, list(CONHECIDOS), 1, 0.85) or [None])[0]
            if sug:
                res["invalidos"].append("@type '%s' (quis dizer '%s'?)" % (t, sug))
            else:
                res["desconhecidos"].append(t)
            continue
        cat = categoria(t)
        if cat not in REGRAS:
            continue
        # Entidades aninhadas só com referência/nome (publisher, provider...) não são validadas por completo.
        if cat in ("Organization", "LocalBusiness", "Person") and not eh_topo:
            continue
        if cat in ("Review", "AggregateRating", "WebPage") and not eh_topo and cat != "AggregateRating":
            continue
        obrig, recom = REGRAS[cat]
        faltam = [p for p in obrig if not tem(no, p)]
        rec_f = [p for p in recom if not tem(no, p)]
        ex_o, ex_r = extras(cat, no, eh_topo)
        faltam += ex_o
        rec_f += ex_r
        if faltam:
            res["obrigatorias"].append("%s: %s" % (t, ", ".join(dict.fromkeys(faltam))))
        if rec_f:
            res["recomendadas"].append("%s: %s" % (t, ", ".join(dict.fromkeys(rec_f))))
    return res


def urls_relativas(no):
    achadas = []
    for chave in ("@id", "url", "image", "logo", "thumbnailUrl"):
        for v in lista(no.get(chave)):
            if isinstance(v, dict):
                v = v.get("url") or v.get("@id")
            if eh_relativa(v):
                achadas.append("%s='%s'" % (chave, str(v)[:60]))
    return achadas


# ---------------------------------------------------------------- agregador de achados

class Agregador:
    """Junta, por regra, as páginas aplicáveis e as que falharam."""

    def __init__(self):
        self.aplica = {}      # id -> set(url)
        self.falhas = {}      # id -> [(url, msg)]
        self.ordem = []

    def checa(self, id, url, ok, msg=""):
        if id not in self.aplica:
            self.aplica[id] = set()
            self.ordem.append(id)
        self.aplica[id].add(url)
        if not ok:
            self.falhas.setdefault(id, []).append((url, msg))

    def emitir(self, rel):
        for id in self.ordem:
            pilar, grav, titulo, corr, esf, modo = META[id]
            falhas = self.falhas.get(id, [])
            urls = list(dict.fromkeys(u for u, _ in falhas))
            msgs = list(dict.fromkeys(m for _, m in falhas if m))
            ev = "; ".join(msgs[:3])
            if falhas:
                ev = "%d de %d página(s): %s" % (len(urls), len(self.aplica[id]), ev) if ev else \
                    "%d de %d página(s)" % (len(urls), len(self.aplica[id]))
            if modo == "info":
                rel.add(id, pilar, "info", False, titulo, ev, urls, corr, esf, aviso=True)
            elif modo == "aviso":
                rel.add(id, pilar, grav, not falhas, titulo, ev, urls, corr, esf, aviso=bool(falhas))
            else:
                rel.add(id, pilar, grav, not falhas, titulo, ev, urls, corr, esf)


# ---------------------------------------------------------------- análise de uma página

def analisar_pagina(url, r, ag, eh_home):
    """Analisa uma página já baixada. Registra regras no agregador e devolve o resumo da página."""
    a = analisar_html(r.texto, r.final)
    nos = tipos_jsonld(a["jsonld_objs"])
    topos = topo(a["jsonld_objs"])
    ids_topo = set(id(n) for n in topos)
    refs = referencias(a["jsonld_objs"])
    resumo = {"url": url, "status": r.status, "tipos": [], "ids": [], "microdata": a["microdata"],
              "rdfa": a["rdfa"], "blocos_jsonld": len(a["jsonld"]), "problemas": []}

    def checa(id, ok, msg=""):
        ag.checa(id, url, ok, msg)
        if not ok:
            resumo["problemas"].append({"id": id, "gravidade": META[id][1], "msg": msg})

    if eh_home:
        checa("SCHEMA_HOME_AUSENTE", bool(a["jsonld"]), "nenhum bloco application/ld+json no HTML da home")
    if a["jsonld"] or a["jsonld_erros"]:
        checa("SCHEMA_SINTAXE", not a["jsonld_erros"], "; ".join(a["jsonld_erros"][:2]))

    todos_tipos = []
    obr, inval, rel_, rec = [], [], [], []
    for no in nos:
        tp = tipos_do_no(no)
        todos_tipos += tp
        if isinstance(no.get("@id"), str):
            resumo["ids"].append(no["@id"])
        v = validar_no(no, id(no) in ids_topo)
        obr += v["obrigatorias"]
        rec += v["recomendadas"]
        inval += v["invalidos"]
        rel_ += urls_relativas(no)
        for t in v["desconhecidos"]:
            resumo["problemas"].append({"id": "SCHEMA_TIPO_INVALIDO", "gravidade": "info",
                                        "msg": "tipo '%s' não reconhecido pelo script (confira em schema.org)" % t})
    resumo["tipos"] = sorted(set(todos_tipos))
    resumo["ids"] = list(dict.fromkeys(resumo["ids"]))
    if nos:
        checa("SCHEMA_OBRIGATORIOS", not obr, "; ".join(obr[:3]))
        checa("SCHEMA_TIPO_INVALIDO", not inval, "; ".join(inval[:3]))
        checa("SCHEMA_URL_RELATIVA", not rel_, "; ".join(rel_[:3]))
        checa("SCHEMA_RECOMENDADOS", not rec, "; ".join(rec[:3]))

    # --- descontinuados / informativos
    if "HowTo" in todos_tipos:
        checa("SCHEMA_HOWTO", False, "HowTo na página")
    if "SearchAction" in todos_tipos or any("WebSite" in tipos_do_no(n) and n.get("potentialAction") for n in nos):
        checa("SCHEMA_SEARCHACTION", False, "SearchAction/potentialAction em WebSite")
    if "FAQPage" in todos_tipos:
        checa("SCHEMA_FAQ_RICH", False, "FAQPage na página")

    # --- self-serving
    for n in nos:
        cats = [categoria(t) for t in tipos_do_no(n)]
        if ("LocalBusiness" in cats or "Organization" in cats) and (n.get("aggregateRating") or n.get("review")):
            checa("SCHEMA_AUTOAVALIACAO", False, "%s com aggregateRating/review sobre si mesma" % "/".join(tipos_do_no(n)))
            break
        if "AggregateRating" in cats and isinstance(n.get("itemReviewed"), dict) and \
                any(categoria(t) in ("LocalBusiness", "Organization") for t in tipos_do_no(n["itemReviewed"])):
            checa("SCHEMA_AUTOAVALIACAO", False, "AggregateRating sobre a própria empresa")
            break

    # --- entidade principal
    cands = [n for n in topos if any(categoria(t) in ("LocalBusiness", "Organization") for t in tipos_do_no(n))]
    ent = max(cands, key=len) if cands else None
    resumo["entidade_id"] = ent.get("@id") if ent else None
    if ent is None and eh_home and a["jsonld_objs"]:
        checa("SCHEMA_ENTIDADE_AUSENTE", False, "nenhum Organization/LocalBusiness no JSON-LD da home")
    if ent is not None:
        eid = ent.get("@id")
        fixo = isinstance(eid, str) and bool(re.match(r"^https?://[^/\s]+", eid))
        checa("SCHEMA_ID_FIXO", fixo, "@id ausente" if not eid else "@id '%s' não é absoluto" % str(eid)[:60])
        faltam = [k for k in ("name", "url", "logo") if vazio(ent.get(k))]
        checa("SCHEMA_NOME_URL_LOGO", not faltam, "faltando " + ", ".join(faltam))
        checa("SCHEMA_SAMEAS", not vazio(ent.get("sameAs")), "sem sameAs")
        eh_local = any(categoria(t) == "LocalBusiness" for t in tipos_do_no(ent))
        if eh_local:
            falt = [k for k in ("address", "telephone") if vazio(ent.get(k))]
            checa("SCHEMA_LOCAL_CONTATO", not falt, "faltando " + ", ".join(falt))
            fones = [str(t) for t in lista(ent.get("telephone")) if isinstance(t, (str, int))]
            vis = telefones_visiveis(r.texto)
            if fones and vis:
                ok = any(mesmo_telefone(f, v) for f in fones for v in vis)
                checa("SCHEMA_TELEFONE_VISIVEL", ok,
                      "schema %s, visível na página: %s" % (", ".join(fones), ", ".join(sorted(vis)[:3])))
            sa = " ".join(str(x) for x in lista(ent.get("sameAs")))
            mapa = not vazio(ent.get("hasMap")) or any(p in sa for p in PERFIL_GOOGLE)
            checa("SCHEMA_HASMAP", mapa, "sem hasMap nem Perfil do Google em sameAs")

    # --- Person ligada por @id
    pessoas = [n for n in nos if "Person" in tipos_do_no(n) and id(n) in ids_topo]
    if pessoas and eh_home:
        ligada = any(isinstance(p.get("@id"), str) and p["@id"] in refs for p in pessoas)
        checa("SCHEMA_PERSON_ID", ligada, "Person sem @id ou não referenciada pela entidade (founder/employee/author)")

    # --- breadcrumb nas internas
    if urlparse(r.final).path not in ("", "/") and not eh_home:
        checa("SCHEMA_BREADCRUMB", "BreadcrumbList" in todos_tipos, "página interna sem BreadcrumbList")

    # --- artigo
    for n in nos:
        if categoria(next(iter(tipos_do_no(n)), "")) != "Article":
            continue
        probs = []
        if vazio(n.get("author")) or not any(texto_de(x) for x in lista(n.get("author"))):
            probs.append("sem author.name")
        for k in ("datePublished", "dateModified"):
            if not vazio(n.get(k)) and not data_iso_valida(n.get(k)):
                probs.append("%s '%s' fora do ISO 8601" % (k, str(n.get(k))[:30]))
        checa("SCHEMA_ARTIGO", not probs, "; ".join(probs))

    # --- FAQ no texto visível
    vis_norm = norm_txt(texto_visivel(r.texto))
    for n in nos:
        if "FAQPage" not in tipos_do_no(n):
            continue
        ausentes = []
        for q in lista(n.get("mainEntity")):
            nome = q.get("name") if isinstance(q, dict) else None
            if nome and norm_txt(nome) not in vis_norm:
                ausentes.append(str(nome)[:70])
        checa("SCHEMA_FAQ_VISIVEL", not ausentes, "pergunta fora do texto visível: " + " | ".join(ausentes[:2]))
    return resumo


# ---------------------------------------------------------------- escolha de páginas

def descobrir_urls(home, n):
    """Amostra variada do sitemap: alterna as seções (primeiro segmento do caminho)."""
    p = urlparse(home)
    origem = "%s://%s" % (p.scheme, p.netloc)
    _, _, _, sitemaps = ler_robots(origem)
    cand = sitemaps[:3] or [origem + "/sitemap.xml"]
    todas = []
    for s in cand:
        u, _ = ler_sitemap(s)
        todas += [x for x, _ in u]
    grupos, vistos = {}, {normalizar_url(home)}
    for u in todas:
        nu = normalizar_url(u)
        if not nu or nu in vistos or eh_estatico(nu) or not mesmo_site(nu, p.hostname or ""):
            continue
        vistos.add(nu)
        seg = urlparse(nu).path.strip("/").split("/")[0]
        grupos.setdefault(seg, []).append(nu)
    fila = []
    filas = [g for g in grupos.values()]
    while filas and len(fila) < n:
        for g in list(filas):
            if g:
                fila.append(g.pop(0))
                if len(fila) >= n:
                    break
            if not g:
                filas.remove(g)
    return fila[:n]


# ---------------------------------------------------------------- principal

def entidade_consistente(resumos, ag):
    """O mesmo @id da entidade em todas as páginas em que ela aparece."""
    por_pagina = [(s["url"], s["entidade_id"]) for s in resumos if s.get("entidade_id")]
    if len(por_pagina) < 2:
        return
    ids = set(i for _, i in por_pagina)
    dominante = max(ids, key=lambda i: sum(1 for _, x in por_pagina if x == i))
    for u, i in por_pagina:
        ag.checa("SCHEMA_ID_CONSISTENTE", u, i == dominante,
                 "@id diferente: '%s' (a maioria usa '%s')" % (str(i)[:70], str(dominante)[:70]))


def imprimir_pagina(s):
    print("\n== %s (HTTP %s) ==" % (s["url"], s["status"] or "erro"))
    if s["status"] != 200:
        print("  página não analisada: %s" % s.get("erro", "status diferente de 200"))
        return
    print("  Tipos: %s" % (", ".join(s["tipos"]) or "nenhum (JSON-LD ausente)"))
    if s["ids"]:
        print("  @ids: %s" % ", ".join(s["ids"][:6]))
    if s["microdata"] or s["rdfa"]:
        print("  Microdata/RDFa: %d / %d" % (s["microdata"], s["rdfa"]))
    reais = [p for p in s["problemas"] if p["gravidade"] != "info"]
    print("  Problemas: %d" % len(reais))
    for p in s["problemas"]:
        print("   - [%s] %s: %s" % (p["gravidade"], p["id"], p["msg"][:150]))


def main(argv=None):
    utf8()
    ap = argparse.ArgumentParser(description="Dados estruturados (JSON-LD): validação e regras do método.")
    ap.add_argument("url")
    ap.add_argument("--urls", nargs="*", default=[], help="páginas específicas (além da home)")
    ap.add_argument("--max-paginas", type=int, default=25, help="URLs do sitemap na amostra (padrão 25)")
    ap.add_argument("--json", dest="saida")
    args = ap.parse_args(argv)

    home = normalizar_alvo(args.url)
    if not home:
        print("URL inválida: %s" % args.url)
        return 2
    if args.urls:
        extra = [normalizar_url(u) for u in args.urls]
        extra = [u for u in extra if u]
    else:
        extra = descobrir_urls(home, args.max_paginas)
    paginas = list(dict.fromkeys([home] + extra))
    print("Dados estruturados de %s: %d página(s)" % (home, len(paginas)))

    ag = Agregador()
    resumos = []
    for i, u in enumerate(paginas):
        r = buscar(u)
        if r.status != 200 or not r.eh_html():
            resumos.append({"url": u, "status": r.status, "erro": r.erro or "não é HTML 200", "tipos": [], "ids": [],
                            "problemas": [], "microdata": 0, "rdfa": 0})
            if i == 0:
                ag.checa("SCHEMA_HOME_AUSENTE", u, False, "home não respondeu 200 (%s)" % (r.status or r.erro))
            imprimir_pagina(resumos[-1])
            continue
        s = analisar_pagina(u, r, ag, i == 0)
        resumos.append(s)
        imprimir_pagina(s)
    entidade_consistente(resumos, ag)

    rel = Relatorio("schema", home)
    print("\n== Achados do site ==")
    ag.emitir(rel)
    rel.dados = {"paginas": [{k: s[k] for k in ("url", "status", "tipos", "ids", "microdata", "rdfa", "problemas")}
                             for s in resumos]}
    rel.imprimir_placar()
    rel.salvar(args.saida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
