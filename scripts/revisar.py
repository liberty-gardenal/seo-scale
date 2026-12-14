#!/usr/bin/env python3
"""Revisor de conteúdo antes de publicar e planilha de mudanças para quem tem a fonte.

Uso:
  python revisar.py texto ALVO [ALVO ...] [--ymyl] [--json SAIDA.json] [--palavras-min 300]
  python revisar.py duplicados ALVO|PASTA [...] [--min-palavras 25] [--json SAIDA.json]
  python revisar.py planilha RASTREIO.json [--csv SAIDA.csv]   (ou --rastreio-csv RASTREIO.csv)

ALVO é URL, arquivo .html ou arquivo .md (frontmatter opcional com title: e description:).
`texto` e `duplicados` só leem (GET/HEAD públicos); não alteram nada. A `planilha` implementa a
regra "sem a fonte, texto vira lista": URL | campo | valor_atual | problema | valor_novo | motivo | status.
Saída JSON no contrato de `comum.Relatorio`. Exit 1 se houver falha crítica.
"""
import argparse
import csv
import io
import json
import os
import re
import sys
import time
from html.parser import HTMLParser
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum  # noqa: E402

PAUSA_LINKS = 0.2
MAX_LINKS = 60
BASE_FALSA = "https://exemplo.com.br/"

# ---------------------------------------------------------------- leitura dos alvos

BLOCOS_TXT = ("h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "td", "th", "summary", "blockquote", "dd")
QUEBRAS = {"div", "section", "article", "main", "ul", "ol", "table", "tr", "br", "details", "aside", "form"}
IGNORAR = {"script", "style", "noscript", "svg", "template", "nav", "footer", "head"}


class _Blocos(HTMLParser):
    """Sequência de blocos de texto visível: [{'tipo','texto','link'}]."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocos, self._tipo, self._buf, self._link, self._ign, self._a = [], None, [], False, 0, 0

    def _fecha(self):
        t = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        if t:
            tipo = self._tipo if self._tipo in ("h1", "h2", "h3", "h4", "h5", "h6", "p") else (
                "li" if self._tipo in ("li", "td", "th", "summary", "dd") else
                "p" if self._tipo == "blockquote" else "txt")
            self.blocos.append({"tipo": tipo, "texto": t, "link": self._link})
        self._buf, self._tipo, self._link = [], None, False

    def handle_starttag(self, tag, attrs):
        if tag in IGNORAR:
            self._ign += 1
            return
        if tag in BLOCOS_TXT:
            self._fecha()
            self._tipo = tag
        elif tag in QUEBRAS:
            self._fecha()
        elif tag == "a" and dict(attrs).get("href"):
            self._link = True

    def handle_endtag(self, tag):
        if tag in IGNORAR:
            self._ign = max(0, self._ign - 1)
        elif tag in BLOCOS_TXT:
            self._fecha()

    def handle_data(self, data):
        if not self._ign:
            self._buf.append(data)

    def close(self):
        super().close()
        self._fecha()


def _limpa_md(t):
    t = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", t)
    t = re.sub(r"\[([^\]]*)\]\(([^)]*)\)", r"\1", t)
    t = re.sub(r"(\*\*|__|`|~~)", "", t)
    t = re.sub(r"(?<!\w)[*_]([^*_]+)[*_](?!\w)", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def _frontmatter(txt):
    meta = {}
    m = re.match(r"^---\s*\n(.*?)\n---\s*(\n|$)", txt, re.S)
    if m:
        for linha in m.group(1).splitlines():
            k, _, v = linha.partition(":")
            if _:
                meta[k.strip().lower()] = v.strip().strip("'\"")
        txt = txt[m.end():]
    return meta, txt


def ler_markdown(txt):
    meta, corpo = _frontmatter(txt)
    blocos, links, par, em_codigo = [], [], [], False
    link_par = False

    def fecha():
        nonlocal par, link_par
        if par:
            blocos.append({"tipo": "p", "texto": _limpa_md(" ".join(par)), "link": link_par})
        par, link_par = [], False

    for linha in corpo.splitlines():
        s = linha.strip()
        if s.startswith("```"):
            fecha()
            em_codigo = not em_codigo
            continue
        if em_codigo:
            continue
        for _t, u in re.findall(r"(?<!!)\[([^\]]*)\]\(([^)\s]*)", linha):
            links.append(u)
        tem_link = bool(re.search(r"(?<!!)\[[^\]]*\]\([^)]+\)", linha))
        m = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", s)
        if not s:
            fecha()
        elif m:
            fecha()
            blocos.append({"tipo": "h%d" % len(m.group(1)), "texto": _limpa_md(m.group(2)), "link": tem_link})
        elif re.match(r"^([-*+]|\d+[.)])\s+", s):
            fecha()
            blocos.append({"tipo": "li", "texto": _limpa_md(re.sub(r"^([-*+]|\d+[.)])\s+", "", s)), "link": tem_link})
        elif s.startswith("|"):
            fecha()
            if re.match(r"^\|?[\s:\-|]+\|?$", s):
                continue
            celulas = [_limpa_md(c) for c in s.strip("|").split("|")]
            blocos.append({"tipo": "li", "texto": " | ".join(c for c in celulas if c), "link": tem_link})
        else:
            par.append(s)
            link_par = link_par or tem_link
    fecha()
    return meta, blocos, links


def carregar(alvo):
    """Lê o alvo e devolve um dict de fatos. 'erro' preenchido se não deu para ler."""
    f = {"alvo": alvo, "eh_url": alvo.startswith(("http://", "https://")), "titulo": None, "descricao": None,
         "blocos": [], "links": [], "jsonld_objs": [], "erro": "", "base": BASE_FALSA}
    if f["eh_url"]:
        r = comum.buscar(alvo)
        if r.status != 200:
            f["erro"] = f"status {r.status or r.erro}"
            return f
        html, f["base"] = r.texto, r.final
    elif not os.path.isfile(alvo):
        f["erro"] = "arquivo não encontrado"
        return f
    else:
        with open(alvo, encoding="utf-8", errors="replace") as fh:
            html = fh.read()
    if alvo.lower().endswith((".md", ".markdown")):
        meta, f["blocos"], hrefs = ler_markdown(html)
        f["titulo"], f["descricao"] = meta.get("title"), meta.get("description")
        host = urlparse(f["base"]).hostname
        f["links"] = [{"href": h, "interno": h.startswith(("/", "./", "../")) or (
            h.startswith("http") and comum.mesmo_site(h, host))} for h in hrefs
            if h and not h.startswith(("#", "mailto:", "tel:", "javascript:"))]
        return f
    fatos = comum.analisar_html(html, f["base"])
    f["titulo"], f["descricao"] = fatos["title"], fatos["description"]
    f["jsonld_objs"] = fatos["jsonld_objs"]
    f["links"] = [{"href": l["href"], "interno": l["interno"]} for l in fatos["links"]]
    p = _Blocos()
    try:
        p.feed(html)
        p.close()
    except Exception:
        pass
    f["blocos"] = p.blocos
    return f


# ---------------------------------------------------------------- utilidades de texto

def palavras(t):
    return len(re.findall(r"\w+", t))


def norm(t):
    t = re.sub(r"[^\w\s]", " ", t.lower())
    return re.sub(r"\s+", " ", t).strip()


INTERROG = re.compile(r"^(como|o que|oque|quanto|quantos|quantas|qual|quais|quando|onde|por que|porque|quem|"
                      r"posso|preciso|vale|existe|devo|pode)\b", re.I)


def eh_pergunta(t):
    return t.endswith("?") or bool(INTERROG.match(t))


FRASES_GARANTIA = [r"garantia de primeira p[áa]gina", r"garantimos", r"garantid[oa]s?", r"indexa[çc][ãa]o garantida",
                   r"primeiro lugar garantido"]
FRASES_SUPER = [r"a melhor", r"o melhor", r"os melhores", r"as melhores", r"l[íi]der", r"n[úu]mero 1", r"n[º°o]\.? ?1",
                r"o maior"]
RE_GARANTIA = re.compile(r"(?<!\w)(" + "|".join(FRASES_GARANTIA) + r")(?!\w)", re.I)
RE_SUPER = re.compile(r"(?<!\w)(" + "|".join(FRASES_SUPER) + r")(?!\w)", re.I)
RE_TEL_EXEMPLO = re.compile(r"9{4,5}[-\s.]?9{4}|0000[-\s.]?0000|\(\s?00\s?\)|9?x{4,5}[-\s.]?x{4}|"
                            r"12345[-\s.]?6789|1234[-\s.]?5678", re.I)
RE_EMAIL_EXEMPLO = re.compile(r"[\w.+-]+@(exemplo|example)\b[\w.]*", re.I)
RE_PCT = re.compile(r"\d+(?:[.,]\d+)?\s*(%|por cento)")
RE_GRANDE = re.compile(r"(?<![\d\-.,])(\d{1,3}(?:\.\d{3})+|\d{4,})(?![\d\-])")
RE_FONTE = re.compile(r"\b(segundo|fonte|dados de|pesquisa|estudo|de acordo com|conforme)\b", re.I)
RE_SELO = re.compile(r"\b5[.,]0\b[^.\n]{0,30}google|\b\d[.,]\d\s*(?:/\s*5\s*)?(?:estrelas|no google)|\b\d\s*estrelas", re.I)
RE_AVALIACOES = re.compile(r"\b\d+\s+avalia[çc](?:ões|oes|ão|ao)\b", re.I)
RE_REGISTRO = re.compile(r"\b(CRM|CRO|CRP|CRN|OAB|CREA|CREFITO|CRF|CRMV|COREN|CREF)\b[\s\-/:.]*[A-Z]{0,2}[\s\-/:.]*\d{3,}")
RE_PENDENTE = re.compile(r"valida[çc][ãa]o do profissional pendente", re.I)
RE_AUTOR = re.compile(r"\b(revisad[oa] por|escrit[oa] por|autor(?:ia)?\s*:|por d[r]a?\b|dr\.|dra\.)", re.I)


def frases(t):
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", t) if s.strip()]


def eh_ano(n):
    return n.isdigit() and 1900 <= int(n) <= 2100


def trecho(t, m, raio=40):
    return t[max(0, m.start() - raio): m.end() + raio].replace("\n", " ")


# ---------------------------------------------------------------- subcomando texto

def revisar_alvo(R, f, ymyl, palavras_min):
    alvo, urls = f["alvo"], [f["alvo"]]
    blocos = f["blocos"]

    def add(id, pilar, grav, ok, titulo, ev="", corr="", aviso=False, esforco="baixo"):
        R.add(id, pilar, grav, ok, f"{titulo} [{os.path.basename(alvo) if not f['eh_url'] else alvo}]",
              ev, urls, corr, esforco, aviso)

    if f["erro"]:
        add("TEXTO_ACESSO", "conteudo", "critico", False, "Alvo legível", f["erro"], "Corrija o caminho ou a URL.")
        return
    corpo = " ".join(b["texto"] for b in blocos)
    visivel = " ".join(x for x in [f["titulo"] or "", f["descricao"] or "", corpo])
    # título e descrição
    t = f["titulo"] or ""
    n = len(t)
    add("TEXTO_TITULO", "conteudo", "importante", 25 <= n <= 60, "Título de 25 a 60 caracteres",
        f"{n} caracteres: {t[:80]!r}" if t else "sem título",
        "Escreva um título com a palavra principal e entre 25 e 60 caracteres.",
        aviso=(60 < n <= 65))
    d = f["descricao"] or ""
    n = len(d)
    add("TEXTO_DESCRICAO", "conteudo", "importante", 70 <= n <= 155, "Descrição de 70 a 155 caracteres",
        f"{n} caracteres" if d else "sem descrição", "Escreva uma descrição de 70 a 155 caracteres que convide ao clique.",
        aviso=(155 < n <= 165))
    h1s = [b["texto"] for b in blocos if b["tipo"] == "h1"]
    add("TEXTO_H1", "conteudo", "importante", len(h1s) == 1, "Exatamente um H1",
        f"{len(h1s)} H1: {h1s[:3]}", "Deixe um único H1 por página.")
    # resposta direta
    cands = []
    for i, b in enumerate(blocos):
        if b["tipo"] == "h1" and not any(c[0] == "h1" for c in cands):
            for b2 in blocos[i + 1:]:
                if b2["tipo"] == "p":
                    cands.append(("h1", palavras(b2["texto"]), b2["texto"]))
                    break
        if b["tipo"] == "h2" and eh_pergunta(b["texto"]) and not any(c[0] == "h2" for c in cands):
            for b2 in blocos[i + 1:]:
                if b2["tipo"] in ("h1", "h2", "h3"):
                    break
                if b2["tipo"] == "p":
                    cands.append(("h2", palavras(b2["texto"]), b2["texto"]))
                    break
    ev = "; ".join(f"depois do {c[0].upper()}: {c[1]} palavras" for c in cands) or "nenhum parágrafo depois do H1"
    if any(40 <= c[1] <= 60 for c in cands):
        add("TEXTO_RESPOSTA_DIRETA", "conteudo", "importante", True, "Resposta direta de 40 a 60 palavras", ev)
    elif any(c[1] <= 80 for c in cands):
        add("TEXTO_RESPOSTA_DIRETA", "conteudo", "importante", False, "Resposta direta de 40 a 60 palavras", ev,
            "Ajuste o primeiro parágrafo para 40 a 60 palavras que respondam à pergunta.", aviso=True)
    else:
        add("TEXTO_RESPOSTA_DIRETA", "conteudo", "importante", False, "Resposta direta de 40 a 60 palavras", ev,
            "Abra a página (ou o primeiro H2 em pergunta) com um parágrafo curto que responda de uma vez.")
    # estrutura
    h2s = [b["texto"] for b in blocos if b["tipo"] == "h2"]
    add("TEXTO_H2_MIN", "conteudo", "menor", len(h2s) >= 2, "Pelo menos 2 H2", f"{len(h2s)} H2",
        "Divida o texto em seções com H2.")
    perg = [h for h in h2s if eh_pergunta(h)]
    add("TEXTO_H2_PERGUNTA", "geo", "menor", bool(perg), "H2 em forma de pergunta (bom para GEO)",
        f"{len(perg)} de {len(h2s)} H2", "Reescreva ao menos um H2 como a pergunta que o cliente faz.",
        aviso=not perg)
    npal = palavras(corpo)
    add("TEXTO_TAMANHO", "conteudo", "menor", npal >= palavras_min, f"Pelo menos {palavras_min} palavras",
        f"{npal} palavras", "Aprofunde o conteúdo com o que o leitor ainda precisa saber.")
    # links
    internos = sorted({l["href"] for l in f["links"] if l["interno"]})
    add("TEXTO_LINKS_INTERNOS", "conteudo", "menor", len(internos) >= 1, "Pelo menos 1 link interno",
        f"{len(internos)} links internos", "Ligue esta página a páginas relacionadas do mesmo site.")
    if f["eh_url"]:
        unicos = []
        for l in f["links"]:
            if l["href"] not in unicos:
                unicos.append(l["href"])
        quebrados, redirects = [], []
        for u in unicos[:MAX_LINKS]:
            if not u.startswith(("http://", "https://")):
                continue
            r = comum.cabeca(u)
            if r.status == 0 or r.status >= 400:
                quebrados.append(f"{u} ({r.status or r.erro})")
            elif 300 <= r.status < 400:
                redirects.append(f"{u} ({r.status})")
            time.sleep(PAUSA_LINKS)
        add("TEXTO_LINKS_QUEBRADOS", "conteudo", "importante", not quebrados, "Links sem 4xx/5xx/erro",
            "; ".join(quebrados[:8]) or f"{min(len(unicos), MAX_LINKS)} links testados", "Troque ou remova os links quebrados.")
        add("TEXTO_LINKS_REDIRECT", "conteudo", "menor", not redirects, "Links sem redirect",
            "; ".join(redirects[:8]), "Aponte o link direto para o destino final.")
    # placeholder e contatos de exemplo
    # título e H1 com o padrão amplo; corpo só com termos fortes ("teste do pezinho" é conteúdo legítimo)
    ph = [(nome, m) for nome, tx, pad in (("título", f["titulo"] or "", comum.PLACEHOLDER),
                                          ("H1", " ".join(h1s), comum.PLACEHOLDER),
                                          ("corpo", corpo, comum.PLACEHOLDER_TEXTO))
          for m in [pad.search(tx)] if m]
    add("TEXTO_PLACEHOLDER", "conteudo", "critico", not ph, "Sem placeholder ou texto de teste",
        "; ".join(f"{n}: {m.group(2)!r}" for n, m in ph), "Troque pelo texto real antes de publicar.")
    ex = [m.group(0) for m in RE_TEL_EXEMPLO.finditer(visivel)] + [m.group(0) for m in RE_EMAIL_EXEMPLO.finditer(visivel)]
    hrefs_ex = [l["href"] for l in f["links"] if RE_TEL_EXEMPLO.search(l["href"]) or RE_EMAIL_EXEMPLO.search(l["href"])]
    add("TEXTO_CONTATO_EXEMPLO", "conteudo", "critico", not (ex or hrefs_ex), "Sem WhatsApp, telefone ou e-mail de exemplo",
        "; ".join((ex + hrefs_ex)[:5]), "Use o contato real do cliente.")
    # promessas
    gar = [trecho(visivel, m) for m in RE_GARANTIA.finditer(visivel)]
    add("TEXTO_PROMESSA", "conteudo", "importante", not gar, "Sem promessa de resultado garantido",
        "; ".join(gar[:3]), "Prometa prazo de entrega e medição, não posição (references/promessas.md).")
    sup = [trecho(visivel, m) for m in RE_SUPER.finditer(visivel)]
    add("TEXTO_SUPERLATIVO", "conteudo", "critico" if ymyl else "importante", not sup,
        "Sem superlativo sem prova" + (" (YMYL: código de ética veta)" if ymyl else ""),
        "; ".join(sup[:3]), "Troque por fato verificável (anos de atuação, método, número com fonte).")
    # número sem fonte
    sem = []
    for b in blocos:
        for fr in frases(b["texto"]):
            grandes = [x for x in RE_GRANDE.findall(fr) if not eh_ano(x.replace(".", ""))]
            if (RE_PCT.search(fr) or grandes) and not b["link"] and not RE_FONTE.search(fr):
                sem.append(fr[:100])
    add("TEXTO_NUMERO_SEM_FONTE", "conteudo", "menor", not sem, "Números e porcentagens com fonte",
        "; ".join(sem[:3]), "Revisão humana: cite a fonte na mesma frase ou remova o número.", aviso=bool(sem))
    # estilo
    tr = [trecho(visivel, m) for m in re.finditer("—", visivel)]
    add("TEXTO_TRAVESSAO", "conteudo", "menor", not tr, "Sem travessão longo",
        f"{len(tr)} ocorrência(s): {tr[0] if tr else ''}", "Troque por vírgula, ponto ou dois-pontos.")
    # selo de avaliação
    tipos = comum.tipos_jsonld(f["jsonld_objs"])
    real = any("aggregateRating" in n for n in tipos) or bool(RE_AVALIACOES.search(visivel))
    selo = RE_SELO.search(visivel)
    add("TEXTO_SELO_AVALIACAO", "conteudo", "importante", not (selo and not real), "Selo de avaliação com avaliações visíveis",
        trecho(visivel, selo) if selo else "", "Mostre as avaliações reais (e o schema) ou tire o selo.",
        aviso=bool(selo and not real))

    def tipo_de(n):
        t = n.get("@type")
        return t if isinstance(t, list) else [t]

    # FAQPage
    for n in tipos:
        if "FAQPage" in tipo_de(n):
            qs = n.get("mainEntity") or []
            qs = qs if isinstance(qs, list) else [qs]
            nomes = [q.get("name", "") for q in qs if isinstance(q, dict)]
            vis = norm(visivel)
            falt = [q for q in nomes if q and norm(q) not in vis]
            add("TEXTO_FAQ_VISIVEL", "conteudo", "importante", not falt, "Perguntas do FAQPage visíveis no texto",
                "; ".join(falt[:4]) or f"{len(nomes)} perguntas", "Mostre cada pergunta do schema na página.")
            break
    # YMYL
    if ymyl:
        tem_pessoa = any({"Person", "Physician", "Dentist"} & set(tipo_de(n)) or "author" in n for n in tipos)
        add("TEXTO_YMYL_AUTOR", "autoridade", "importante", tem_pessoa or bool(RE_AUTOR.search(visivel)),
            "YMYL: autor ou revisor identificável", "", "Identifique o profissional (validação do profissional) no texto e no schema.")
        ok = bool(RE_REGISTRO.search(visivel) or RE_PENDENTE.search(visivel))
        add("TEXTO_YMYL_REGISTRO", "autoridade", "critico", ok, "YMYL: registro profissional ou aviso de validação pendente",
            "", "Cite autor/revisor com registro (CRM, CRO, CRP, CRN, OAB, CREA) ou escreva \"validação do profissional pendente\".")
    R.dados.setdefault("alvos", {})[alvo] = {"palavras": npal, "h2": len(h2s), "links_internos": len(internos)}


def cmd_texto(args):
    R = comum.Relatorio("revisar-texto", ", ".join(args.alvos))
    for a in args.alvos:
        print(f"\n== {a}")
        revisar_alvo(R, carregar(a), args.ymyl, args.palavras_min)
    R.imprimir_placar()
    R.salvar(args.json)
    return 1 if any(a["gravidade"] == "critico" and a["estado"] == "falha" for a in R.achados) else 0


# ---------------------------------------------------------------- subcomando duplicados

def expandir(alvos):
    out = []
    for a in alvos:
        if os.path.isdir(a):
            for raiz, _, arqs in sorted(os.walk(a)):
                out += [os.path.join(raiz, x) for x in sorted(arqs) if x.lower().endswith((".md", ".html", ".htm"))]
        else:
            out.append(a)
    return out


def agrupar_duplicados(alvos, min_palavras):
    """-> lista de {'texto','alvos'} (parágrafos idênticos ou quase em 2+ alvos)."""
    grupos = []  # {'norm','set','texto','alvos':[...]}
    for a in alvos:
        f = carregar(a)
        for b in f["blocos"]:
            if b["tipo"] not in ("p", "li") or palavras(b["texto"]) < min_palavras:
                continue
            n = norm(b["texto"])
            s = set(n.split())
            for g in grupos:
                if g["norm"] == n or (len(s & g["set"]) / max(1, len(s | g["set"])) >= 0.9):
                    if a not in g["alvos"]:
                        g["alvos"].append(a)
                    break
            else:
                grupos.append({"norm": n, "set": s, "texto": b["texto"], "alvos": [a]})
    return [g for g in grupos if len(g["alvos"]) >= 2]


def cmd_duplicados(args):
    alvos = expandir(args.alvos)
    R = comum.Relatorio("revisar-duplicados", ", ".join(args.alvos))
    dup = agrupar_duplicados(alvos, args.min_palavras)
    for g in dup:
        R.add("DUPLICADO_PARAGRAFO", "conteudo", "importante", False, f"Parágrafo repetido em {len(g['alvos'])} alvos",
              f"{g['texto'][:60]!r}", g["alvos"], "Reescreva cada página com informação própria; enchimento modular vira conteúdo duplicado.",
              "medio")
    if not dup:
        R.add("DUPLICADO_PARAGRAFO", "conteudo", "importante", True, "Sem parágrafos repetidos entre alvos",
              f"{len(alvos)} alvos lidos", alvos)
    R.dados["alvos"] = alvos
    R.imprimir_placar()
    R.salvar(args.json)
    return 0


# ---------------------------------------------------------------- subcomando planilha

COLUNAS = ["url", "campo", "valor_atual", "problema", "valor_novo", "motivo", "status"]
MOTIVOS = {
    ("title", "ausente"): "Página sem título: o Google inventa um e o resultado perde clique.",
    ("title", "longo"): "Título acima de 60 caracteres é cortado no resultado.",
    ("title", "curto"): "Título abaixo de 25 caracteres desperdiça espaço e a palavra principal.",
    ("title", "duplicado"): "Títulos iguais confundem o Google sobre qual página responde a cada busca.",
    ("description", "ausente"): "Sem descrição, o Google monta um trecho aleatório.",
    ("description", "longo"): "Descrição acima de 155 caracteres é cortada.",
    ("description", "curto"): "Descrição abaixo de 70 caracteres não convence ao clique.",
    ("description", "duplicado"): "Descrições iguais em várias páginas não diferenciam o resultado.",
    ("h1", "ausente"): "Sem H1, falta o tema principal da página para leitor e robô.",
    ("h1", "duplicado"): "H1 igual em várias páginas: cada página precisa do seu assunto.",
}


def achar_paginas(dados):
    if isinstance(dados, list):
        return dados if dados and isinstance(dados[0], dict) else []
    if not isinstance(dados, dict):
        return []
    for k in ("paginas", "páginas", "pages", "urls", "rastreio", "resultados"):
        v = dados.get(k)
        if isinstance(v, list) and (not v or isinstance(v[0], dict)):
            return v
    for v in dados.values():
        if isinstance(v, dict):
            r = achar_paginas(v)
            if r:
                return r
        elif isinstance(v, list) and v and isinstance(v[0], dict) and ("url" in v[0] or "u" in v[0]):
            return v
    return []


def _pega(p, *chaves):
    for k in chaves:
        if k in p and p[k] is not None:
            return p[k]
    return None


def _num(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return None


def normalizar_pagina(p):
    h1 = _pega(p, "h1", "h1s")
    if isinstance(h1, list):
        h1 = h1[0] if h1 else ""
    titulo = _pega(p, "titulo", "title") or ""
    desc = _pega(p, "descricao", "description", "meta_description") or ""
    tl = _num(_pega(p, "titulo_len", "title_len"))
    dl = _num(_pega(p, "descricao_len", "description_len", "desc_len"))
    return {"url": _pega(p, "url", "u") or "", "titulo": str(titulo), "descricao": str(desc), "h1": str(h1 or ""),
            "titulo_len": tl if tl is not None else len(str(titulo)),
            "descricao_len": dl if dl is not None else len(str(desc)),
            "status": _num(_pega(p, "status", "codigo"))}


def gerar_planilha(paginas):
    pgs = [normalizar_pagina(p) for p in paginas]
    pgs = [p for p in pgs if p["url"] and (p["status"] is None or p["status"] == 200)]
    contagem = {"title": {}, "description": {}, "h1": {}}
    for p in pgs:
        for campo, v in (("title", p["titulo"]), ("description", p["descricao"]), ("h1", p["h1"])):
            if v.strip():
                contagem[campo][norm(v)] = contagem[campo].get(norm(v), 0) + 1
    linhas = []

    def add(p, campo, atual, prob, chave):
        linhas.append({"url": p["url"], "campo": campo, "valor_atual": atual, "problema": prob, "valor_novo": "",
                       "motivo": MOTIVOS[(campo, chave)], "status": "pendente"})

    for p in pgs:
        for campo, txt, n, lim in (("title", p["titulo"], p["titulo_len"], (25, 60)),
                                   ("description", p["descricao"], p["descricao_len"], (70, 155)),
                                   ("h1", p["h1"], len(p["h1"].strip()), None)):
            atual = txt or (f"({n} caracteres)" if n else "")
            if n == 0:
                add(p, campo, "", "ausente", "ausente")
                continue
            if lim and n > lim[1]:
                add(p, campo, atual, f"longo ({n} caracteres)", "longo")
            elif lim and n < lim[0]:
                add(p, campo, atual, f"curto ({n} caracteres)", "curto")
            if txt.strip():
                c = contagem[campo].get(norm(txt), 0)
                if c > 1:
                    add(p, campo, atual, f"duplicado com {c - 1} páginas", "duplicado")
    return linhas


def ler_rastreio_csv(caminho):
    with open(caminho, encoding="utf-8-sig", newline="") as fh:
        return [dict(r) for r in csv.DictReader(fh)]


def cmd_planilha(args):
    if args.rastreio_csv:
        paginas = ler_rastreio_csv(args.rastreio_csv)
    elif args.rastreio:
        with open(args.rastreio, encoding="utf-8") as fh:
            j = json.load(fh)
        paginas = achar_paginas(j.get("dados", j) if isinstance(j, dict) else j)
    else:
        print("Informe RASTREIO.json ou --rastreio-csv.", file=sys.stderr)
        return 2
    if not paginas:
        print("Nenhuma página encontrada no rastreio.", file=sys.stderr)
        return 2
    linhas = gerar_planilha(paginas)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUNAS)
    w.writeheader()
    w.writerows(linhas)
    if args.csv:
        os.makedirs(os.path.dirname(os.path.abspath(args.csv)), exist_ok=True)
        with open(args.csv, "w", encoding="utf-8-sig", newline="") as fh:
            fh.write(buf.getvalue())
        print(f"{len(linhas)} linhas em {args.csv}")
    else:
        print(buf.getvalue(), end="")
    return 0


def main(argv=None):
    comum.utf8()
    ap = argparse.ArgumentParser(description="Revisor de conteúdo e planilha de mudanças.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("texto", help="revisa páginas antes de publicar")
    t.add_argument("alvos", nargs="+")
    t.add_argument("--ymyl", action="store_true", help="tema de saúde/finanças/direito: exige autor e registro")
    t.add_argument("--json")
    t.add_argument("--palavras-min", type=int, default=300)
    d = sub.add_parser("duplicados", help="parágrafos repetidos entre páginas")
    d.add_argument("alvos", nargs="+")
    d.add_argument("--min-palavras", type=int, default=25)
    d.add_argument("--json")
    p = sub.add_parser("planilha", help="planilha de mudanças a partir do rastreio")
    p.add_argument("rastreio", nargs="?")
    p.add_argument("--rastreio-csv")
    p.add_argument("--csv")
    a = ap.parse_args(argv)
    return {"texto": cmd_texto, "duplicados": cmd_duplicados, "planilha": cmd_planilha}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
