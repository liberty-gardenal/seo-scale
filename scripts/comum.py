#!/usr/bin/env python3
"""Base comum dos scripts do SEO Scale (só Python 3.9+, sem dependências).

Três coisas vivem aqui, e todo script novo deve usá-las em vez de reinventar:

1. `buscar(url)`: GET/HEAD público que registra a cadeia de redirects, o tempo e os cabeçalhos.
2. `analisar_html(texto, url)`: lê a página como o Google e as IAs leem (HTML cru, sem JavaScript).
3. `Relatorio`: o contrato de saída. Todo script grava o mesmo formato de JSON, e o
   orquestrador (`seo_scale.py`) junta tudo numa nota por pilar e num backlog.

Contrato do JSON (`Relatorio.salvar`):

    {
      "ferramenta": "rastreio", "versao": "1.0", "alvo": "https://x", "data": "AAAA-MM-DD HH:MM",
      "placar": {"passa": 10, "total": 12, "nota": 83},
      "achados": [
        {"id": "TITULO_DUPLICADO", "pilar": "conteudo", "gravidade": "importante", "estado": "falha",
         "titulo": "...", "evidencia": "...", "urls": ["..."], "correcao": "...", "esforco": "baixo"}
      ],
      "dados": {...livre, por ferramenta...}
    }

Pilares: tecnico, conteudo, velocidade, geo, autoridade, medicao.
Gravidade: critico (peso 5), importante (3), menor (1), info (fora da nota).
Estado: ok, falha, aviso (aviso e info não entram na nota).
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse, urlunparse

VERSAO = "1.0"

UA_NAV = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
UA_SEO_SCALE = "Mozilla/5.0 (compatible; SEOScale/1.0; auditoria SEO)"

# User-agents reais dos robôs que importam. "Bot que não entra não cita."
BOTS = {
    "Googlebot": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "Bingbot": "Mozilla/5.0 (compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm)",
    "GPTBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.2; +https://openai.com/gptbot)",
    "OAI-SearchBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; OAI-SearchBot/1.0; +https://openai.com/searchbot)",
    "ChatGPT-User": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ChatGPT-User/1.0; +https://openai.com/bot)",
    "ClaudeBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)",
    "PerplexityBot": "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)",
    "Applebot": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15 (Applebot/0.1; +http://www.apple.com/go/applebot)",
}
# Tokens de robots.txt que não são user-agent de rastreio, mas controlam uso por IA.
TOKENS_ROBOTS_IA = ["GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot",
                    "Claude-User", "PerplexityBot", "Perplexity-User", "Google-Extended",
                    "Applebot-Extended", "CCBot", "Bytespider", "meta-externalagent"]

PILARES = ("tecnico", "conteudo", "velocidade", "geo", "autoridade", "medicao")
GRAVIDADES = {"critico": 5, "importante": 3, "menor": 1, "info": 0}
ESTADOS = ("ok", "falha", "aviso")
ESFORCOS = ("baixo", "medio", "alto")

# Para slug e título: "teste" num slug ou título publicado quase sempre é página de teste.
PLACEHOLDER = re.compile(r"(^|[^a-z])(teste|testes|test|a-confirmar|a confirmar|lorem|ipsum|placeholder|"
                         r"exemplo\.com|example\.com|xxxx|em breve|coming soon)([^a-z]|$)", re.I)
# Para o corpo do texto: só termos fortes ("teste do pezinho" é conteúdo legítimo).
PLACEHOLDER_TEXTO = re.compile(r"(^|[^a-z])(lorem ipsum|lorem|ipsum dolor|placeholder|a-confirmar|a confirmar|"
                               r"xxxx+|\{\{[^}]*\}\}|\[inserir[^\]]*\]|texto aqui|seu texto)([^a-z]|$)", re.I)


def agora():
    return time.strftime("%Y-%m-%d %H:%M")


def hoje():
    return time.strftime("%Y-%m-%d")


def utf8():
    """Garante saída UTF-8 no terminal (chamar no início do main)."""
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8")
        except Exception:
            pass


# ---------------------------------------------------------------- rede

class _SemRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_OPENER = urllib.request.build_opener(_SemRedirect)


class Resposta:
    """Resultado de uma busca. `status` 0 = erro de rede/TLS/timeout (detalhe em `erro`)."""

    def __init__(self, url):
        self.url = url            # pedida
        self.final = url          # depois dos redirects
        self.status = 0
        self.headers = {}         # chaves em minúsculas
        self.corpo = b""
        self.cadeia = []          # [(status, url)] de cada salto antes do final
        self.ms = 0               # tempo total
        self.ttfb_ms = 0          # tempo até o primeiro byte da última resposta
        self.erro = ""

    @property
    def texto(self):
        cs = "utf-8"
        m = re.search(r"charset=([\w-]+)", self.headers.get("content-type", ""), re.I)
        if m:
            cs = m.group(1)
        try:
            return self.corpo.decode(cs, "replace")
        except LookupError:
            return self.corpo.decode("utf-8", "replace")

    @property
    def saltos(self):
        return len(self.cadeia)

    def h(self, nome):
        return self.headers.get(nome.lower(), "")

    def eh_html(self):
        return "html" in self.h("content-type").lower() or self.texto.lstrip()[:15].lower().startswith(("<!doctype", "<html"))

    def __repr__(self):
        return f"<Resposta {self.status} {self.final} saltos={self.saltos}>"


def buscar(url, ua=UA_NAV, metodo="GET", seguir=True, timeout=20, max_bytes=3_000_000, max_saltos=10, headers=None):
    """GET (ou HEAD) que segue redirects à mão para registrar a cadeia. Nunca levanta exceção.

    `headers` acrescenta cabeçalhos ao pedido (ex.: {"Accept-Encoding": "gzip, br"}). O corpo não é
    descomprimido: use só para inspecionar cabeçalhos quando pedir compressão."""
    r = Resposta(url)
    atual = url
    inicio = time.time()
    for _ in range(max_saltos + 1):
        cab = {"User-Agent": ua, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
               "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8"}
        cab.update(headers or {})
        t0 = time.time()
        try:
            req = urllib.request.Request(atual, method=metodo, headers=cab)
            resp = _OPENER.open(req, timeout=timeout)
            status, headers = resp.status, resp.headers
            corpo = resp.read(max_bytes) if metodo != "HEAD" else b""
        except urllib.error.HTTPError as e:
            status, headers = e.code, e.headers or {}
            try:
                corpo = e.read(max_bytes) if (metodo != "HEAD" and e.fp) else b""
            except Exception:
                corpo = b""
        except Exception as e:  # rede, DNS, TLS, timeout
            r.status, r.erro, r.final = 0, f"{type(e).__name__}: {e}"[:200], atual
            r.ms = int((time.time() - inicio) * 1000)
            return r
        r.ttfb_ms = int((time.time() - t0) * 1000)
        hd = {k.lower(): v for k, v in dict(headers).items()}
        if status in (301, 302, 303, 307, 308) and seguir and hd.get("location"):
            r.cadeia.append((status, atual))
            atual = juntar(atual, hd["location"]) or hd["location"]
            continue
        r.status, r.headers, r.corpo, r.final = status, hd, corpo, atual
        break
    else:
        r.erro = f"mais de {max_saltos} redirects (loop?)"
    r.ms = int((time.time() - inicio) * 1000)
    return r


def cabeca(url, ua=UA_NAV, seguir=False, timeout=15):
    """HEAD barato; cai para GET se o servidor recusar HEAD (403/405/501)."""
    r = buscar(url, ua=ua, metodo="HEAD", seguir=seguir, timeout=timeout)
    if r.status in (0, 403, 405, 501):
        r2 = buscar(url, ua=ua, metodo="GET", seguir=seguir, timeout=timeout, max_bytes=65536)
        if r2.status:
            return r2
    return r


# ---------------------------------------------------------------- URLs

def juntar(base, u):
    """urljoin que devolve None quando a URL é malformada (colchete solto, porta não numérica)."""
    try:
        r = urljoin(base, (u or "").strip())
        urlparse(r).port
        return r
    except (ValueError, TypeError):
        return None


def url_valida(u):
    """True se é http(s) com host e o urllib consegue interpretá-la."""
    try:
        p = urlparse(u)
        p.port
    except (ValueError, TypeError):
        return False
    return p.scheme in ("http", "https") and bool(p.hostname)


def normalizar_url(u, base=None):
    """URL absoluta, sem fragmento, host em minúsculas, sem porta padrão. Mantém a query. None se inválida."""
    if base:
        u = juntar(base, u)
    if not u or not url_valida(u.strip()):
        return None
    p = urlparse(u.strip())
    host = (p.hostname or "").lower()
    if p.port and not ((p.scheme == "http" and p.port == 80) or (p.scheme == "https" and p.port == 443)):
        host = f"{host}:{p.port}"
    caminho = p.path or "/"
    return urlunparse((p.scheme, host, caminho, "", p.query, ""))


def mesmo_site(u, host):
    """True se a URL é do mesmo host (ignorando www. e porta)."""
    try:
        h = (urlparse(u).hostname or "").lower()
    except ValueError:
        return False
    alvo = (host or "").lower().split(":")[0]
    return h.removeprefix("www.") == alvo.removeprefix("www.")


ESTATICO = re.compile(r"\.(png|jpe?g|gif|webp|avif|svg|ico|css|js|mjs|map|pdf|zip|rar|mp4|webm|mp3|woff2?|ttf|eot|xml|txt|json)$", re.I)


def eh_estatico(u):
    try:
        return bool(ESTATICO.search(urlparse(u).path))
    except ValueError:
        return False


# ---------------------------------------------------------------- HTML

class _Leitor(HTMLParser):
    VAZIOS = {"script", "style", "noscript", "template", "svg"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.d = {"title": None, "description": None, "robots": "", "canonical": None, "lang": None,
                  "viewport": None, "charset": None, "h": [], "links": [], "imagens": [], "hreflang": [],
                  "og": {}, "twitter": {}, "jsonld": [], "scripts": 0, "scripts_bloqueantes": 0,
                  "css": 0, "iframes": [], "base": None, "meta_refresh": None, "amp": None,
                  "prev": None, "next": None, "microdata": 0, "rdfa": 0, "videos": 0}
        self._pilha = []
        self._txt = []
        self._title = None
        self._h = None
        self._a = None
        self._ld = None

    def handle_starttag(self, tag, attrs):
        a = {k.lower(): (v or "") for k, v in attrs}
        d = self.d
        if "itemscope" in a or "itemtype" in a:
            d["microdata"] += 1
        if "typeof" in a or "vocab" in a:
            d["rdfa"] += 1
        if tag == "html":
            d["lang"] = a.get("lang") or None
        elif tag == "base" and a.get("href"):
            d["base"] = a["href"]
        elif tag == "title" and d["title"] is None:
            self._title = []
        elif tag == "meta":
            nome = (a.get("name") or a.get("property") or a.get("http-equiv") or "").lower()
            cont = a.get("content", "")
            if a.get("charset"):
                d["charset"] = a["charset"]
            if nome == "description" and d["description"] is None:
                d["description"] = cont.strip()
            elif nome in ("robots", "googlebot"):
                d["robots"] = (d["robots"] + "," + cont.lower()).strip(",")
            elif nome == "viewport":
                d["viewport"] = cont
            elif nome == "refresh":
                d["meta_refresh"] = cont
            elif nome.startswith("og:"):
                d["og"].setdefault(nome, cont)
            elif nome.startswith("twitter:"):
                d["twitter"].setdefault(nome, cont)
        elif tag == "link":
            rel = a.get("rel", "").lower().split()
            href = a.get("href", "")
            if "canonical" in rel and d["canonical"] is None:
                d["canonical"] = href.strip()
            elif "alternate" in rel and a.get("hreflang"):
                d["hreflang"].append((a["hreflang"].lower(), href.strip()))
            elif "amphtml" in rel:
                d["amp"] = href
            elif "prev" in rel:
                d["prev"] = href
            elif "next" in rel:
                d["next"] = href
            elif "stylesheet" in rel:
                d["css"] += 1
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._h = [int(tag[1]), []]
        elif tag == "a":
            self._a = {"href": a.get("href", "").strip(), "rel": a.get("rel", "").lower(), "texto": [],
                       "title": a.get("title", ""), "img_alt": None}
        elif tag == "img":
            img = {"src": a.get("src") or a.get("data-src") or "", "alt": a.get("alt"),
                   "width": a.get("width"), "height": a.get("height"), "loading": a.get("loading"),
                   "srcset": bool(a.get("srcset")), "fetchpriority": a.get("fetchpriority")}
            d["imagens"].append(img)
            if self._a is not None:
                self._a["img_alt"] = a.get("alt") or ""
        elif tag == "script":
            tipo = a.get("type", "").lower()
            if tipo == "application/ld+json":
                self._ld = []
            elif "src" in a:
                d["scripts"] += 1
                if not ("async" in a or "defer" in a or tipo == "module") and self._na_head():
                    d["scripts_bloqueantes"] += 1
        elif tag == "iframe":
            d["iframes"].append(a.get("src", ""))
        elif tag == "video":
            d["videos"] += 1
        if tag not in ("meta", "link", "img", "br", "hr", "input", "base", "source", "wbr", "area", "col", "embed", "param", "track"):
            self._pilha.append(tag)

    def _na_head(self):
        return "body" not in self._pilha

    def handle_endtag(self, tag):
        d = self.d
        if tag == "title" and self._title is not None:
            d["title"] = re.sub(r"\s+", " ", "".join(self._title)).strip()
            self._title = None
        elif tag in ("h1", "h2", "h3", "h4", "h5", "h6") and self._h:
            d["h"].append((self._h[0], re.sub(r"\s+", " ", "".join(self._h[1])).strip()))
            self._h = None
        elif tag == "a" and self._a is not None:
            self._a["texto"] = re.sub(r"\s+", " ", "".join(self._a["texto"])).strip()
            d["links"].append(self._a)
            self._a = None
        elif tag == "script" and self._ld is not None:
            d["jsonld"].append("".join(self._ld).strip())
            self._ld = None
        if tag in self._pilha:
            while self._pilha:
                if self._pilha.pop() == tag:
                    break

    def handle_data(self, data):
        if self._title is not None:
            self._title.append(data)
        if self._ld is not None:
            self._ld.append(data)
            return
        if self._h:
            self._h[1].append(data)
        if self._a is not None:
            self._a["texto"].append(data)
        if not any(t in self.VAZIOS for t in self._pilha) and self._title is None:
            self._txt.append(data)


def analisar_html(texto, url):
    """Fatos da página lidos do HTML cru. Links e imagens já vêm absolutos.

    Devolve dict com: title, description, robots, noindex, nofollow, canonical (absoluto), lang,
    viewport, charset, h1 (lista de textos), headings [(nivel, texto)], links [{href, texto, rel,
    interno, nofollow}], imagens [{src, alt, width, height, loading, ...}], hreflang [(lang, url)],
    og, twitter, jsonld (lista de str), jsonld_objs (parse; erros em jsonld_erros), palavras,
    texto (amostra de 5000 chars), texto_completo (todo o texto visível), telefones (dos links tel:), kb, scripts, scripts_bloqueantes, css, iframes, meta_refresh.
    """
    L = _Leitor()
    try:
        L.feed(texto or "")
        L.close()
    except Exception:
        pass
    d = L.d
    base = (juntar(url, d["base"]) if d["base"] else None) or url
    host = urlparse(url).hostname or ""
    links, telefones = [], []
    for a in d["links"]:
        h = a["href"]
        if h.lower().startswith("tel:"):
            telefones.append(h[4:].strip())
            continue
        if not h or h.startswith(("#", "javascript:", "mailto:", "data:")):
            continue
        absu = normalizar_url(h, base)
        if not absu:
            continue
        links.append({"href": absu, "texto": a["texto"] or (a["img_alt"] or ""), "rel": a["rel"],
                      "interno": mesmo_site(absu, host), "nofollow": "nofollow" in a["rel"]})
    for img in d["imagens"]:
        if img["src"] and not img["src"].startswith("data:"):
            img["src"] = juntar(base, img["src"]) or ""
    texto_puro = re.sub(r"\s+", " ", " ".join(L._txt)).strip()
    objs, erros = [], []
    for bloco in d["jsonld"]:
        try:
            objs.append(json.loads(bloco))
        except Exception as e:
            erros.append(f"{type(e).__name__}: {str(e)[:120]}")
    can = juntar(base, d["canonical"]) if d["canonical"] else None
    robots = d["robots"]
    return {
        "title": d["title"], "description": d["description"], "robots": robots,
        "noindex": "noindex" in robots or "none" in robots.split(","), "nofollow": "nofollow" in robots,
        "canonical": can, "lang": d["lang"], "viewport": d["viewport"], "charset": d["charset"],
        "h1": [t for n, t in d["h"] if n == 1], "headings": d["h"], "links": links,
        "imagens": d["imagens"], "hreflang": [(l, j) for l, u in d["hreflang"] for j in [juntar(base, u)] if j],
        "og": d["og"], "twitter": d["twitter"], "jsonld": d["jsonld"], "jsonld_objs": objs,
        "jsonld_erros": erros, "palavras": len(re.findall(r"\w{2,}", texto_puro)),
        "texto": texto_puro[:5000], "texto_completo": texto_puro, "telefones": telefones, "kb": round(len((texto or "").encode("utf-8")) / 1024, 1),
        "scripts": d["scripts"], "scripts_bloqueantes": d["scripts_bloqueantes"], "css": d["css"],
        "iframes": d["iframes"], "meta_refresh": d["meta_refresh"], "amp": d["amp"],
        "microdata": d["microdata"], "rdfa": d["rdfa"], "videos": d["videos"],
    }


def tipos_jsonld(objs):
    """Lista achatada de todos os nós JSON-LD (resolve @graph e listas)."""
    nos = []

    def visita(o):
        if isinstance(o, list):
            for x in o:
                visita(x)
        elif isinstance(o, dict):
            if "@graph" in o:
                visita(o["@graph"])
            if "@type" in o:
                nos.append(o)
            for k, v in o.items():
                if k != "@graph" and isinstance(v, (dict, list)):
                    visita(v)
    visita(objs)
    return nos


# ---------------------------------------------------------------- robots e sitemap

def ler_robots(origem, ua=UA_NAV):
    """Baixa e interpreta robots.txt. -> (status, texto, grupos {agente: [(diretiva, valor)]}, sitemaps)."""
    r = buscar(origem.rstrip("/") + "/robots.txt", ua=ua)
    texto = r.texto if r.status == 200 else ""
    grupos, atuais, sitemaps, ultimo_ua = {}, [], [], False
    for linha in texto.splitlines():
        linha = linha.split("#", 1)[0].strip()
        if ":" not in linha:
            continue
        k, v = [x.strip() for x in linha.split(":", 1)]
        k = k.lower()
        if k == "user-agent":
            if not ultimo_ua:
                atuais = []
            atuais.append(v.lower())
            grupos.setdefault(v.lower(), [])
            ultimo_ua = True
        elif k == "sitemap":
            sm = juntar(origem.rstrip("/") + "/", v)
            if sm and url_valida(sm):
                sitemaps.append(sm)
        else:
            ultimo_ua = False
            for ag in atuais:
                grupos.setdefault(ag, []).append((k, v))
    return r.status, texto, grupos, sitemaps


def robots_permite(grupos, agente, caminho="/"):
    """Regra do Google: grupo mais específico; dentro dele, a regra mais longa vence; allow ganha empate."""
    agente = agente.lower()
    regras = None
    for nome in sorted(grupos, key=len, reverse=True):
        if nome != "*" and nome in agente:
            regras = grupos[nome]
            break
    if regras is None:
        regras = grupos.get("*", [])
    melhor, permite = -1, True
    for k, v in regras:
        if k not in ("allow", "disallow") or (k == "disallow" and v == ""):
            continue
        padrao = "^" + re.escape(v).replace(r"\*", ".*")
        if padrao.endswith(r"\$"):
            padrao = padrao[:-2] + "$"
        if re.match(padrao, caminho):
            if len(v) > melhor or (len(v) == melhor and k == "allow"):
                melhor, permite = len(v), (k == "allow")
    return permite


def ler_sitemap(url, ua=UA_NAV, limite=50000, _prof=0):
    """Lê sitemap ou índice de sitemaps (recursivo, até 2 níveis). -> (urls [(loc, lastmod)], problemas [str])."""
    r = buscar(url, ua=ua)
    probs, urls = [], []
    if r.status != 200:
        return [], [f"{url}: status {r.status or r.erro}"]
    corpo = r.corpo
    if url.endswith(".gz") or corpo[:2] == b"\x1f\x8b":
        import gzip
        try:
            corpo = gzip.decompress(corpo)
        except Exception:
            return [], [f"{url}: gzip inválido"]
    t = corpo.decode("utf-8", "replace")
    if not re.search(r"<(urlset|sitemapindex)", t):
        return [], [f"{url}: responde 200 mas não é XML de sitemap (erro de servidor no corpo?)"]
    if re.search(r"<sitemapindex", t):
        if _prof >= 2:
            return [], [f"{url}: índice aninhado demais"]
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", t):
            if not url_valida(loc.replace("&amp;", "&")):
                probs.append(f"{url}: <loc> inválida no índice: {loc[:120]}")
                continue
            u, p = ler_sitemap(loc.replace("&amp;", "&"), ua, limite - len(urls), _prof + 1)
            urls += u
            probs += p
            if len(urls) >= limite:
                break
        return urls[:limite], probs
    for bloco in re.findall(r"<url>(.*?)</url>", t, re.S):
        loc = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", bloco)
        lm = re.search(r"<lastmod>\s*([^<\s]+)\s*</lastmod>", bloco)
        if loc:
            u = loc.group(1).replace("&amp;", "&")
            if url_valida(u):
                urls.append((u, lm.group(1) if lm else None))
            else:
                probs.append(f"{url}: <loc> inválida: {u[:120]}")
    return urls[:limite], probs


# ---------------------------------------------------------------- contrato de saída

class Relatorio:
    """Coleta achados no formato comum e calcula a nota ponderada por gravidade."""

    def __init__(self, ferramenta, alvo, silencioso=False):
        self.ferramenta, self.alvo, self.silencioso = ferramenta, alvo, silencioso
        self.achados, self.dados = [], {}

    def add(self, id, pilar, gravidade, ok, titulo, evidencia="", urls=None, correcao="", esforco="baixo", aviso=False):
        """Registra um achado. `ok` True/False; `aviso=True` marca como aviso (fora da nota)."""
        assert pilar in PILARES, pilar
        assert gravidade in GRAVIDADES, gravidade
        estado = "aviso" if aviso else ("ok" if ok else "falha")
        a = {"id": id, "pilar": pilar, "gravidade": gravidade, "estado": estado, "titulo": titulo,
             "evidencia": str(evidencia)[:1000], "urls": list(urls or [])[:50], "correcao": correcao, "esforco": esforco}
        self.achados.append(a)
        if not self.silencioso:
            marca = {"ok": "OK   ", "falha": "FALHA", "aviso": "AVISO"}[estado]
            print(f"[{marca}] ({gravidade[:4]}) {titulo}" + (f" · {a['evidencia'][:160]}" if a["evidencia"] else ""))
        return a

    def placar(self):
        return placar(self.achados)

    def json(self):
        return {"ferramenta": self.ferramenta, "versao": VERSAO, "alvo": self.alvo, "data": agora(),
                "placar": self.placar(), "achados": self.achados, "dados": self.dados}

    def salvar(self, caminho):
        if not caminho:
            return None
        os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
        with open(caminho, "w", encoding="utf-8") as fh:
            json.dump(self.json(), fh, ensure_ascii=False, indent=1)
        if not self.silencioso:
            print(f"Salvo em {caminho}")
        return caminho

    def imprimir_placar(self):
        p = self.placar()
        print(f"\nPlacar {self.ferramenta}: {p['passa']}/{p['total']} · nota {p['nota']}/100")


def placar(achados):
    """Nota 0-100 ponderada por gravidade; aviso e info ficam fora."""
    conta = [a for a in achados if a["estado"] != "aviso" and GRAVIDADES.get(a["gravidade"], 0) > 0]
    peso_total = sum(GRAVIDADES[a["gravidade"]] for a in conta)
    peso_ok = sum(GRAVIDADES[a["gravidade"]] for a in conta if a["estado"] == "ok")
    nota = round(100 * peso_ok / peso_total) if peso_total else None
    return {"passa": sum(a["estado"] == "ok" for a in conta), "total": len(conta), "nota": nota}


def salvar_json(caminho, obj):
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1)


def normalizar_alvo(u):
    """'dominio.com' -> 'https://dominio.com/'."""
    u = u.strip()
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    return normalizar_url(u)
