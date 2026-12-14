#!/usr/bin/env python3
"""Velocidade e Core Web Vitals (pilar Velocidade).

Duas fontes, sempre separadas:
1. PageSpeed Insights v5 (Google): dados de CAMPO (usuários reais, Chrome UX Report) e de LABORATÓRIO
   (Lighthouse). Chave opcional na variável de ambiente SEO_PSI_KEY (ou PSI_API_KEY); sem chave funciona
   com limite baixo. Em 429/erro, uma nova tentativa após 5 s e depois cai para o modo local.
2. Modo local (sempre roda; é o único com --sem-psi): TTFB, tamanho e compressão do HTML, peso estimado
   dos recursos, imagem do herói com lazy, fontes sem font-display, cache de estáticos etc.

Uso:
  python3 velocidade.py https://dominio.com.br [--urls U1 U2 ...] [--estrategia mobile|desktop|ambas]
                        [--json saida.json] [--sem-psi]

Fatos do método:
- INP substituiu o FID em março de 2024. Aprovação de Core Web Vitals = percentil 75 de campo
  (LCP <= 2,5 s, INP <= 200 ms, CLS <= 0,1).
- Site pequeno costuma não ter dados de campo: o laboratório vira só indicativo.
- Nota 100 do Lighthouse não prova SEO (lei 6 do método: não confie no verde).
Credencial nunca é impressa.
"""
import argparse
import concurrent.futures
import json
import os
import re
import statistics
import sys
import time
import urllib.request
from urllib.parse import quote, urljoin, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import (UA_NAV, Relatorio, analisar_html, buscar, cabeca, juntar, mesmo_site,  # noqa: E402
                   normalizar_alvo, normalizar_url, utf8)

PSI_URL = "https://www.googleapis.com/pagespeedonline/v5/runPagespeed"
ESPERA_RETRY = 5

# Limiares oficiais (bom, ruim): <= bom é FAST; > ruim é SLOW. Tempos em ms; CLS sem unidade.
LIMIARES = {"lcp": (2500, 4000), "inp": (200, 500), "cls": (0.1, 0.25), "fcp": (1800, 3000), "ttfb": (800, 1800)}

CAMPO_API = {"lcp": "LARGEST_CONTENTFUL_PAINT_MS", "inp": "INTERACTION_TO_NEXT_PAINT",
             "cls": "CUMULATIVE_LAYOUT_SHIFT_SCORE", "fcp": "FIRST_CONTENTFUL_PAINT_MS",
             "ttfb": "EXPERIMENTAL_TIME_TO_FIRST_BYTE"}

# id -> (pilar, gravidade padrão, título, correção, esforço, modo). modo: nota | aviso | info
META = {
    "VEL_CWV_CAMPO": ("velocidade", "importante", "Core Web Vitals de campo aprovados no celular (p75)",
                      "Atacar primeiro o LCP (imagem do topo, servidor, CSS bloqueante) e o INP (JavaScript pesado).", "alto", "nota"),
    "VEL_SEM_CAMPO": ("velocidade", "info", "Dados de campo (CrUX) disponíveis",
                      "Site com pouco tráfego não tem dados de campo; use o laboratório como indicativo e meça de novo com mais acessos.", "baixo", "info"),
    "VEL_LCP_LAB": ("velocidade", "importante", "LCP de laboratório no celular até 4 s",
                    "Otimizar a imagem do topo (peso, fetchpriority, sem lazy), TTFB e CSS bloqueante.", "medio", "nota"),
    "VEL_TBT": ("velocidade", "importante", "Total Blocking Time até 600 ms",
                "Reduzir e adiar JavaScript de terceiros (chat, pixels, mapas).", "medio", "nota"),
    "VEL_CLS_LAB": ("velocidade", "importante", "CLS de laboratório até 0,25",
                    "Reservar espaço (width/height) para imagens, anúncios e fontes.", "medio", "nota"),
    "VEL_SCORE": ("velocidade", "importante", "Nota de performance do Lighthouse no celular de 50 ou mais",
                  "Seguir as oportunidades listadas; começar por imagens e JavaScript.", "medio", "nota"),
    "VEL_LIGHTHOUSE_SEO": ("velocidade", "info", "Nota SEO do Lighthouse (informativa)",
                           "Nota 100 do Lighthouse não prova SEO: confira rastreio, conteúdo e indexação de verdade.", "baixo", "info"),
    "VEL_PSI_INDISPONIVEL": ("velocidade", "info", "PSI indisponível: só o modo local foi usado",
                             "Tente de novo mais tarde ou use a chave SEO_PSI_KEY (limite maior).", "baixo", "info"),
    "VEL_RESPONDE": ("velocidade", "critico", "Página responde 200 para a medição local",
                     "Sem resposta 200 não há o que medir: veja servidor, DNS, firewall e redirects (sonda.py).", "medio", "nota"),
    "VEL_TTFB": ("velocidade", "menor", "TTFB (mediana de 3 medições) até 0,8 s",
                 "Cache de página, servidor/plano melhor, CDN.", "medio", "nota"),
    "VEL_COMPRESSAO": ("velocidade", "importante", "HTML comprimido (gzip ou brotli)",
                       "Ativar compressão gzip/br no servidor.", "baixo", "nota"),
    "VEL_HTML_PESADO": ("velocidade", "menor", "HTML com menos de 500 KB",
                        "Reduzir HTML/JSON embutido e markup repetido.", "medio", "nota"),
    "VEL_PESO_TOTAL": ("velocidade", "importante", "Peso estimado da home (amostra de recursos) até 3 MB",
                       "Comprimir imagens (WebP/AVIF), remover vídeo pesado do topo, adiar JS.", "medio", "nota"),
    "VEL_RECURSOS_ERRO": ("velocidade", "menor", "Recursos da home sem erro HTTP",
                          "Corrigir ou remover referências a arquivos que dão 4xx/5xx.", "baixo", "nota"),
    "VEL_LCP_LAZY": ("velocidade", "importante", "Imagem do herói sem loading=\"lazy\"",
                     "Tirar loading=lazy da imagem do topo (é o LCP) e usar fetchpriority=\"high\".", "baixo", "nota"),
    "VEL_FETCHPRIORITY": ("velocidade", "menor", "Imagem do herói com fetchpriority=\"high\"",
                          "Adicionar fetchpriority=\"high\" na imagem principal do topo.", "baixo", "aviso"),
    "VEL_IMG_DIMENSOES": ("velocidade", "menor", "Imagens com width e height",
                          "Informar width e height em todas as imagens (evita deslocamento de layout).", "baixo", "nota"),
    "VEL_VIDEO_TOPO": ("velocidade", "importante", "Sem vídeo autoplay pesando no topo",
                       "Trocar por imagem de capa e carregar o vídeo só no clique.", "medio", "nota"),
    "VEL_YOUTUBE_FACADE": ("velocidade", "menor", "YouTube só no clique (facade), sem iframe no carregamento",
                           "Usar imagem + botão que injeta o iframe ao clicar (lite-youtube).", "baixo", "nota"),
    "VEL_FONT_DISPLAY": ("velocidade", "menor", "Fontes com font-display (swap/optional)",
                         "Adicionar font-display: swap no @font-face (ou display=swap no Google Fonts).", "baixo", "nota"),
    "VEL_CACHE_ESTATICOS": ("velocidade", "importante", "Estáticos com hash em cache de 1 ano",
                            "Cache-Control: public, max-age=31536000, immutable para arquivos com hash no nome.", "baixo", "nota"),
    "VEL_CACHE_IMMUTABLE": ("velocidade", "menor", "Estáticos com hash marcados como immutable",
                            "Adicionar immutable ao Cache-Control dos arquivos com hash.", "baixo", "aviso"),
    "VEL_CACHE_HTML": ("velocidade", "menor", "HTML sem cache longo",
                       "HTML deve ter no-cache ou max-age curto, senão o visitante vê versão velha.", "baixo", "nota"),
}


# ---------------------------------------------------------------- agregador

class Agregador:
    """Por regra: URLs aplicáveis, falhas (com gravidade) e evidências. Emite um achado por regra."""

    def __init__(self):
        self.aplica, self.falhas, self.ordem, self.extra = {}, {}, [], {}

    def reg(self, id, url, ok, msg="", gravidade=None, id_meta=None):
        if id not in self.aplica:
            self.aplica[id] = set()
            self.ordem.append(id)
            self.extra[id] = id_meta
        self.aplica[id].add(url)
        if not ok:
            self.falhas.setdefault(id, []).append((url, msg, gravidade))

    def emitir(self, rel):
        for id in self.ordem:
            meta = self.extra[id] or META[id]
            pilar, grav, titulo, corr, esf, modo = meta
            falhas = self.falhas.get(id, [])
            urls = list(dict.fromkeys(u for u, _, _ in falhas))
            msgs = list(dict.fromkeys(m for _, m, _ in falhas if m))
            ev = "; ".join(msgs[:3])
            ordem = ["info", "menor", "importante", "critico"]
            if falhas:
                grav = max([g or grav for _, _, g in falhas], key=lambda g: ordem.index(g))
            if modo == "info":
                if falhas:
                    rel.add(id, pilar, "info", False, titulo, ev, urls, corr, esf, aviso=True)
            elif modo == "aviso":
                rel.add(id, pilar, grav, not falhas, titulo, ev, urls, corr, esf, aviso=bool(falhas))
            else:
                rel.add(id, pilar, grav, not falhas, titulo, ev, urls, corr, esf)


# ---------------------------------------------------------------- PSI

def chave_psi():
    return os.environ.get("SEO_PSI_KEY") or os.environ.get("PSI_API_KEY") or ""


def sem_chave(texto):
    """Remove qualquer parâmetro key= de uma string (URL em mensagem de erro)."""
    return re.sub(r"([?&]key=)[^&\s\"']+", r"\1***", str(texto))


def url_psi(url, estrategia, chave=""):
    cats = "&".join("category=" + c for c in ("performance", "seo", "accessibility", "best-practices"))
    u = "%s?url=%s&strategy=%s&%s" % (PSI_URL, quote(url, safe=""), estrategia, cats)
    if chave:
        u += "&key=" + quote(chave, safe="")
    return u


def consultar_psi(url, estrategia, espera=ESPERA_RETRY, buscador=buscar):
    """-> (dict da resposta | None, mensagem de erro sem a chave). Uma nova tentativa após `espera` s."""
    chave = chave_psi()
    erro = ""
    for tentativa in range(2):
        r = buscador(url_psi(url, estrategia, chave), timeout=120, max_bytes=20_000_000)
        if r.status == 200:
            try:
                return json.loads(r.texto), ""
            except ValueError:
                erro = "resposta do PSI não é JSON"
        else:
            detalhe = ""
            try:
                detalhe = json.loads(r.texto).get("error", {}).get("message", "")[:140]
            except Exception:
                pass
            erro = sem_chave("HTTP %s %s" % (r.status or "erro", detalhe or r.erro)).strip()
            if r.status and r.status not in (429, 500, 502, 503, 504):
                break  # 400 (URL inválida) etc.: repetir não ajuda
        if tentativa == 0:
            time.sleep(espera)
    return None, erro


def categoria_valor(metrica, valor):
    if valor is None:
        return None
    bom, ruim = LIMIARES[metrica]
    return "FAST" if valor <= bom else ("SLOW" if valor > ruim else "AVERAGE")


def _campo(bloco):
    """loadingExperience/originLoadingExperience -> {metrica: {p75, categoria}} (CLS já dividido por 100)."""
    saida = {}
    mets = (bloco or {}).get("metrics") or {}
    for nome, chave in CAMPO_API.items():
        m = mets.get(chave)
        if not isinstance(m, dict) or m.get("percentile") is None:
            continue
        p = m["percentile"]
        if nome == "cls":
            p = round(p / 100.0, 3) if isinstance(p, int) else p  # a API devolve CLS x 100
        cat = m.get("category") or categoria_valor(nome, p)
        saida[nome] = {"p75": p, "categoria": cat}
    return saida


def _num(audits, chave):
    v = (audits.get(chave) or {}).get("numericValue")
    return v if isinstance(v, (int, float)) else None


def _elemento_lcp(audits):
    try:
        det = audits["largest-contentful-paint-element"]["details"]
        for it in det.get("items", []):
            for sub in ([it] + list(it.get("items", []))):
                no = sub.get("node") if isinstance(sub, dict) else None
                if no:
                    return (no.get("snippet") or no.get("selector") or "")[:200]
    except Exception:
        pass
    return ""


def interpretar_psi(dados):
    """Recebe o dict da resposta do PSI v5 e devolve as métricas que o script usa.

    {"campo": {...}, "origem": {...}, "campo_categoria": str, "lab": {...}, "notas": {...},
     "oportunidades": [{id, titulo, ms, bytes}], "lcp_elemento": str}
    """
    lh = (dados or {}).get("lighthouseResult") or {}
    audits = lh.get("audits") or {}
    cats = lh.get("categories") or {}
    notas = {}
    for k in ("performance", "seo", "accessibility", "best-practices"):
        s = (cats.get(k) or {}).get("score")
        notas[k] = round(s * 100) if isinstance(s, (int, float)) else None
    lab = {"lcp_ms": _num(audits, "largest-contentful-paint"), "fcp_ms": _num(audits, "first-contentful-paint"),
           "tbt_ms": _num(audits, "total-blocking-time"), "cls": _num(audits, "cumulative-layout-shift"),
           "speed_index_ms": _num(audits, "speed-index"), "ttfb_ms": _num(audits, "server-response-time")}
    ops = []
    for id, a in audits.items():
        det = a.get("details") or {}
        ms, by = det.get("overallSavingsMs") or 0, det.get("overallSavingsBytes") or 0
        if det.get("type") == "opportunity" and (ms > 0 or by > 0):
            ops.append({"id": id, "titulo": a.get("title", id), "ms": round(ms), "bytes": round(by)})
    ops.sort(key=lambda o: (o["ms"], o["bytes"]), reverse=True)
    le = dados.get("loadingExperience") or {}
    return {"campo": _campo(le), "campo_categoria": le.get("overall_category"),
            "origem": _campo(dados.get("originLoadingExperience")),
            "origem_categoria": (dados.get("originLoadingExperience") or {}).get("overall_category"),
            "lab": lab, "notas": notas, "oportunidades": ops[:8], "lcp_elemento": _elemento_lcp(audits)}


def achados_psi(ag, url, estrategia, m):
    """Transforma as métricas do PSI em achados (pilar velocidade)."""
    rotulo = estrategia
    campo, fonte = m["campo"], "da URL"
    if not any(k in campo for k in ("lcp", "inp", "cls")):
        campo, fonte = m["origem"], "da origem (site inteiro)"
    avaliaveis = {k: v for k, v in campo.items() if k in ("lcp", "inp", "cls")}
    if not avaliaveis:
        ag.reg("VEL_SEM_CAMPO", url, False, "sem dados de campo no PSI (%s): laboratório é só indicativo" % rotulo)
    else:
        ruins = [k for k, v in avaliaveis.items() if v["categoria"] == "SLOW"]
        medios = [k for k, v in avaliaveis.items() if v["categoria"] == "AVERAGE"]
        resumo = ", ".join("%s p75=%s %s" % (k.upper(), _fmt(k, v["p75"]), v["categoria"]) for k, v in avaliaveis.items())
        if ruins:
            grav = "critico" if ("lcp" in ruins or "inp" in ruins) else "importante"
            ag.reg("VEL_CWV_CAMPO", url, False, "%s, %s: reprovado (%s)" % (rotulo, fonte, resumo), grav)
        elif medios:
            ag.reg("VEL_CWV_CAMPO", url, False, "%s, %s: precisa melhorar (%s)" % (rotulo, fonte, resumo), "importante")
        else:
            ag.reg("VEL_CWV_CAMPO", url, True, resumo)
    lab = m["lab"]
    if lab["lcp_ms"] is not None:
        ag.reg("VEL_LCP_LAB", url, lab["lcp_ms"] <= 4000, "LCP de laboratório %.1f s%s" % (
            lab["lcp_ms"] / 1000, (" (elemento: %s)" % m["lcp_elemento"][:80]) if m["lcp_elemento"] else ""))
    if lab["tbt_ms"] is not None:
        ag.reg("VEL_TBT", url, lab["tbt_ms"] <= 600, "TBT %d ms" % lab["tbt_ms"])
    if lab["cls"] is not None:
        ag.reg("VEL_CLS_LAB", url, lab["cls"] <= 0.25, "CLS %.3f" % lab["cls"])
    perf = m["notas"].get("performance")
    if perf is not None:
        ag.reg("VEL_SCORE", url, perf >= 50, "performance %d/100 no %s" % (perf, rotulo))
    if m["notas"].get("seo") is not None:
        ag.reg("VEL_LIGHTHOUSE_SEO", url, False,
               "SEO do Lighthouse %d/100: nota 100 do Lighthouse não prova SEO" % m["notas"]["seo"])
    for o in m["oportunidades"]:
        id = "VEL_OP_" + re.sub(r"[^A-Z0-9]+", "_", o["id"].upper()).strip("_")
        econ = []
        if o["ms"]:
            econ.append("%d ms" % o["ms"])
        if o["bytes"]:
            econ.append("%d KB" % round(o["bytes"] / 1024))
        meta = ("velocidade", "menor", "Oportunidade Lighthouse: %s" % o["titulo"],
                "Aplicar a recomendação do Lighthouse para '%s'." % o["titulo"], "medio", "nota")
        ag.reg(id, url, False, "economia estimada de %s" % " / ".join(econ), id_meta=meta)


def _fmt(metrica, v):
    if v is None:
        return "-"
    if metrica == "cls":
        return "%.2f" % v
    if metrica in ("lcp", "fcp", "ttfb"):
        return "%.1f s" % (v / 1000)
    return "%d ms" % v


def imprimir_psi(url, estrategia, m):
    print("  PSI %s" % estrategia)
    for titulo, campo in (("campo (URL)", m["campo"]), ("campo (origem)", m["origem"])):
        if campo:
            print("    %s: %s" % (titulo, " | ".join("%s %s [%s]" % (k.upper(), _fmt(k, v["p75"]), v["categoria"])
                                                     for k, v in campo.items())))
        else:
            print("    %s: sem dados de campo" % titulo)
    lab = m["lab"]
    print("    laboratório: performance %s | LCP %s | TBT %s | CLS %s | SI %s" % (
        m["notas"].get("performance"), _fmt("lcp", lab["lcp_ms"]),
        "%d ms" % lab["tbt_ms"] if lab["tbt_ms"] is not None else "-",
        _fmt("cls", lab["cls"]), _fmt("lcp", lab["speed_index_ms"])))
    if m["lcp_elemento"]:
        print("    elemento LCP: %s" % m["lcp_elemento"][:120])
    print("    notas Lighthouse: SEO %s | acessibilidade %s | boas práticas %s (nota 100 não prova SEO)" % (
        m["notas"].get("seo"), m["notas"].get("accessibility"), m["notas"].get("best-practices")))
    for o in m["oportunidades"]:
        print("    - %s: %d ms, %d KB" % (o["titulo"][:70], o["ms"], round(o["bytes"] / 1024)))


# ---------------------------------------------------------------- modo local

def comprimido(url):
    """GET com Accept-Encoding gzip, br. -> (content-encoding, bytes transferidos) ou ('', 0)."""
    req = urllib.request.Request(url, headers={"User-Agent": UA_NAV, "Accept-Encoding": "gzip, br",
                                               "Accept": "text/html,*/*;q=0.8"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            corpo = resp.read(3_000_000)
            return (resp.headers.get("Content-Encoding") or "").lower(), len(corpo)
    except Exception:
        return "", 0


def recursos(html, base):
    """URLs de CSS, JS e imagens do HTML (absolutas)."""
    css, js = [], []
    for tag in re.findall(r"<link\b[^>]*>", html, re.I):
        if re.search(r"""rel\s*=\s*["']?[^"'>]*stylesheet""", tag, re.I):
            m = re.search(r"""href\s*=\s*["']([^"']+)""", tag, re.I)
            if m and juntar(base, m.group(1)):
                css.append(juntar(base, m.group(1)))
    for m in re.finditer(r"""<script\b[^>]*\bsrc\s*=\s*["']([^"']+)""", html, re.I):
        if juntar(base, m.group(1)):
            js.append(juntar(base, m.group(1)))
    a = analisar_html(html, base)
    imgs = [i["src"] for i in a["imagens"] if i["src"]]
    return list(dict.fromkeys(css)), list(dict.fromkeys(js)), list(dict.fromkeys(imgs))


def amostra(css, js, imgs, limite=30):
    filas = [list(imgs), list(js), list(css)]
    saida = []
    while any(filas) and len(saida) < limite:
        for f in filas:
            if f and len(saida) < limite:
                saida.append(f.pop(0))
    return saida


def max_age(cc):
    m = re.search(r"max-age\s*=\s*(\d+)", cc or "", re.I)
    return int(m.group(1)) if m else None


def tem_hash(url):
    nome = os.path.basename(urlparse(url).path)
    return bool(re.search(r"[.\-_][0-9a-f]{6,}\.(js|mjs|css|woff2?|png|jpe?g|webp|avif|svg)$", nome, re.I))


def medir_local(url, ag, medicoes=3):
    """Medições locais de uma URL. Registra achados e devolve o dict de métricas."""
    d = {"url": url}
    tt, r = [], None
    for _ in range(medicoes):
        x = buscar(url)
        if x.status == 200:
            tt.append(x.ttfb_ms)
            r = r or x
    if r is None:
        d["erro"] = "página não respondeu 200 (%s)" % (x.erro or "HTTP %s" % x.status)
        ag.reg("VEL_RESPONDE", url, False, d["erro"])
        return d
    d["ttfb_ms"] = int(statistics.median(tt))
    d["ttfb_medicoes_ms"] = tt
    ag.reg("VEL_TTFB", url, d["ttfb_ms"] <= 800, "TTFB mediano %d ms (medições: %s)" % (d["ttfb_ms"], tt),
           "importante" if d["ttfb_ms"] > 1800 else "menor")
    html = r.texto
    d["html_bytes"] = len(r.corpo)
    d["html_kb"] = round(len(r.corpo) / 1024, 1)
    enc, transf = comprimido(r.final)
    d["content_encoding"], d["html_transferido_bytes"] = enc, transf
    if len(r.corpo) > 2048:
        ag.reg("VEL_COMPRESSAO", url, enc in ("gzip", "br", "zstd", "deflate"),
               "HTML de %.0f KB sem Content-Encoding gzip/br" % d["html_kb"])
    ag.reg("VEL_HTML_PESADO", url, d["html_kb"] < 500, "HTML de %.0f KB" % d["html_kb"])
    cc = r.h("cache-control")
    d["cache_control_html"] = cc
    ma = max_age(cc)
    ag.reg("VEL_CACHE_HTML", url, not (ma is not None and ma > 3600 and "no-cache" not in cc.lower()),
           "HTML com Cache-Control '%s'" % cc)

    a = analisar_html(html, r.final)
    # herói
    imgs = [i for i in a["imagens"] if i["src"]]
    if imgs:
        h = imgs[0]
        d["heroi"] = {"src": h["src"], "loading": h["loading"], "fetchpriority": h["fetchpriority"]}
        ag.reg("VEL_LCP_LAZY", url, (h["loading"] or "").lower() != "lazy", "primeira imagem (%s) com loading=\"lazy\"" % h["src"][-60:])
        ag.reg("VEL_FETCHPRIORITY", url, (h["fetchpriority"] or "").lower() == "high",
               "primeira imagem sem fetchpriority=\"high\"")
    sem_dim = [i["src"] for i in imgs if not (i["width"] and i["height"])]
    d["imagens"] = len(imgs)
    d["imagens_sem_dimensoes"] = len(sem_dim)
    if imgs:
        ag.reg("VEL_IMG_DIMENSOES", url, not sem_dim, "%d de %d imagens sem width/height" % (len(sem_dim), len(imgs)))
    # vídeo autoplay no topo
    video = re.search(r"<video\b[^>]*>", html, re.I)
    d["video"] = bool(video)
    if video:
        pos = video.start() / max(len(html), 1)
        autoplay = bool(re.search(r"\bautoplay\b", video.group(0), re.I))
        ag.reg("VEL_VIDEO_TOPO", url, not (autoplay or pos < 0.3),
               "tag <video>%s no HTML (posição %d%% do documento)" % (" com autoplay" if autoplay else "", pos * 100))
    yt = [s for s in a["iframes"] if re.search(r"youtube(-nocookie)?\.com/embed", s)]
    d["youtube_iframes"] = len(yt)
    if yt:
        ag.reg("VEL_YOUTUBE_FACADE", url, False, "%d iframe(s) de YouTube carregados direto" % len(yt))
    # fontes
    css, js, im = recursos(html, r.final)
    blocos = re.findall(r"@font-face\s*\{[^}]*\}", " ".join(re.findall(r"(?is)<style[^>]*>(.*?)</style>", html)), re.I)
    for href in css[:3]:
        if mesmo_site(href, urlparse(r.final).hostname or ""):
            c = buscar(href, max_bytes=500_000)
            if c.status == 200:
                blocos += re.findall(r"@font-face\s*\{[^}]*\}", c.texto, re.I)
    sem_fd = [b for b in blocos if "font-display" not in b.lower()]
    gf = [h for h in re.findall(r"""href\s*=\s*["'](https://fonts\.googleapis\.com/css[^"']*)""", html, re.I) if "display=" not in h]
    d["font_face"], d["font_face_sem_display"], d["google_fonts_sem_display"] = len(blocos), len(sem_fd), len(gf)
    if blocos or gf:
        ag.reg("VEL_FONT_DISPLAY", url, not (sem_fd or gf),
               "%d @font-face sem font-display; %d link(s) Google Fonts sem display=swap" % (len(sem_fd), len(gf)))
    # recursos por HEAD
    alvo = amostra(css, js, im)
    d["recursos_total"] = len(css) + len(js) + len(im)
    d["recursos_amostra"] = len(alvo)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        heads = list(ex.map(lambda u: (u, cabeca(u, seguir=True)), alvo))
    soma, sem_tam, erros, estaticos = len(r.corpo), 0, [], []
    for u, h in heads:
        if h.status == 0 or h.status >= 400:
            erros.append("%s (%s)" % (u[-60:], h.status or "erro"))
            continue
        cl = h.h("content-length")
        if cl.isdigit():
            soma += int(cl)
        else:
            sem_tam += 1
        if tem_hash(u):
            estaticos.append((u, h.h("cache-control")))
    d["peso_amostra_bytes"], d["recursos_sem_tamanho"] = soma, sem_tam
    d["peso_amostra_mb"] = round(soma / 1048576, 2)
    ag.reg("VEL_PESO_TOTAL", url, soma <= 3 * 1048576,
           "%.1f MB (HTML + %d recursos medidos por HEAD, %d sem Content-Length)" % (soma / 1048576, len(heads) - len(erros), sem_tam))
    ag.reg("VEL_RECURSOS_ERRO", url, not erros, "; ".join(erros[:3]))
    d["estaticos_com_hash"] = len(estaticos)
    if estaticos:
        curtos = ["%s (%s)" % (os.path.basename(u), c or "sem Cache-Control") for u, c in estaticos
                  if (max_age(c) or 0) < 31536000]
        sem_imm = [u for u, c in estaticos if "immutable" not in (c or "").lower()]
        ag.reg("VEL_CACHE_ESTATICOS", url, not curtos, "%d de %d estáticos com hash sem max-age de 1 ano: %s" % (
            len(curtos), len(estaticos), "; ".join(curtos[:2])))
        ag.reg("VEL_CACHE_IMMUTABLE", url, not sem_imm, "%d estático(s) com hash sem immutable" % len(sem_imm))
    return d


def imprimir_local(d):
    print("  Local")
    if d.get("erro"):
        print("    %s" % d["erro"])
        return
    print("    TTFB mediano %d ms | HTML %.0f KB (%s) | recursos %d (amostra %d) | peso da amostra %.2f MB" % (
        d["ttfb_ms"], d["html_kb"], d["content_encoding"] or "sem compressão", d["recursos_total"],
        d["recursos_amostra"], d["peso_amostra_mb"]))
    print("    imagens %d (%d sem width/height) | vídeo %s | YouTube iframe %d | @font-face %d (%d sem display)" % (
        d["imagens"], d["imagens_sem_dimensoes"], "sim" if d["video"] else "não", d["youtube_iframes"],
        d["font_face"], d["font_face_sem_display"]))


# ---------------------------------------------------------------- principal

def main(argv=None):
    utf8()
    ap = argparse.ArgumentParser(description="Velocidade: PageSpeed Insights (campo + laboratório) e medições locais.")
    ap.add_argument("url")
    ap.add_argument("--urls", nargs="*", default=[])
    ap.add_argument("--estrategia", choices=["mobile", "desktop", "ambas"], default="mobile")
    ap.add_argument("--json", dest="saida")
    ap.add_argument("--sem-psi", action="store_true", help="só o modo local")
    args = ap.parse_args(argv)

    home = normalizar_alvo(args.url)
    if not home:
        print("URL inválida: %s" % args.url)
        return 2
    urls = list(dict.fromkeys([home] + [u for u in (normalizar_url(x) for x in args.urls) if u]))
    estrategias = ["mobile", "desktop"] if args.estrategia == "ambas" else [args.estrategia]
    estr_achados = "mobile" if "mobile" in estrategias else estrategias[0]

    ag = Agregador()
    dados = {"psi_usado": not args.sem_psi, "psi_disponivel": False, "chave_psi": bool(chave_psi()), "urls": {}}
    psi_ok = not args.sem_psi
    for u in urls:
        print("\n== %s ==" % u)
        item = {"psi": {}, "local": None}
        if psi_ok:
            for est in estrategias:
                bruto, erro = consultar_psi(u, est)
                if bruto is None:
                    print("  PSI indisponível (%s): %s" % (est, erro))
                    ag.reg("VEL_PSI_INDISPONIVEL", u, False, "PSI indisponível: %s" % erro)
                    psi_ok = False
                    break
                dados["psi_disponivel"] = True
                m = interpretar_psi(bruto)
                item["psi"][est] = m
                imprimir_psi(u, est, m)
                if est == estr_achados:
                    achados_psi(ag, u, est, m)
        elif not args.sem_psi:
            ag.reg("VEL_PSI_INDISPONIVEL", u, False, "PSI indisponível (falhou antes); só modo local")
        item["local"] = medir_local(u, ag)
        imprimir_local(item["local"])
        dados["urls"][u] = item

    rel = Relatorio("velocidade", home)
    print("\n== Achados ==")
    ag.emitir(rel)
    rel.dados = dados
    rel.imprimir_placar()
    rel.salvar(args.saida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
