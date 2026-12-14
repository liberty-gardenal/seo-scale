#!/usr/bin/env python3
"""Rastreio do site inteiro com auditoria on-page por URL (só Python 3.9+, sem dependências).

Uso:
  python rastreio.py https://dominio.com.br [--max-paginas 200] [--atraso 0.3]
        [--ua navegador|seoscale|googlebot] [--json saida.json] [--csv saida.csv]
        [--ignorar-robots] [--incluir-query]

Ponto de partida: a URL + todas as URLs do sitemap. Segue links internos (BFS), respeita o
robots.txt do user-agent escolhido e registra a profundidade de clique (home = 0; URL só do
sitemap e sem link a partir da home = órfã, profundidade vazia). Só faz GET e HEAD públicos.

Limites conhecidos: lê o HTML cru (sem JavaScript); o hash e a assinatura de duplicado usam a
amostra de texto de 5000 caracteres que `analisar_html` devolve; amostra de até 50 links externos
e 40 imagens (HEAD) por rodada.
"""
import argparse
import csv
import hashlib
import os
import re
import sys
import time
import zlib
from collections import defaultdict, deque
from urllib.parse import urlparse, urlunparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import (BOTS, PLACEHOLDER, UA_NAV, UA_SEO_SCALE, Relatorio, analisar_html, buscar,  # noqa: E402
                   cabeca, eh_estatico, ler_robots, ler_sitemap, mesmo_site, normalizar_alvo,
                   normalizar_url, robots_permite, tipos_jsonld, utf8)

UAS = {"navegador": UA_NAV, "seoscale": UA_SEO_SCALE, "googlebot": BOTS["Googlebot"]}
MAX_EXTERNOS = 50
MAX_IMAGENS = 40
MAX_COMPARAR = 300
JACCARD_MIN = 0.9
PESADA_BYTES = 200 * 1024
BLOQUEIO_ANTIROBO = (401, 403, 429, 999)
PARAM_RASTREIO = re.compile(r"(^|&)(utm_\w+|gclid|fbclid|msclkid|sessionid|session_id|sid|phpsessid|jsessionid|sessid)=", re.I)
CONTATO = re.compile(r"contat|contact|fale-|obrigad|thank|agradec|privacidade|politica|termos|login|carrinho|checkout", re.I)
FORTES = ("lorem", "ipsum", "placeholder", "a-confirmar", "a confirmar", "xxxx")


# ---------------------------------------------------------------- utilidades

def sem_query(u):
    p = urlparse(u)
    return urlunparse((p.scheme, p.netloc, p.path or "/", "", "", ""))


def chave(u):
    """Forma comparável de uma URL (sem barra final nem fragmento)."""
    n = normalizar_url(u) or u
    p = urlparse(n)
    return urlunparse((p.scheme, p.netloc, p.path.rstrip("/") or "/", "", p.query, ""))


def caminho_robots(u):
    p = urlparse(u)
    return (p.path or "/") + ("?" + p.query if p.query else "")


def ler_tipos(objs):
    tipos = set()
    for n in tipos_jsonld(objs):
        t = n.get("@type")
        for x in (t if isinstance(t, list) else [t]):
            if isinstance(x, str):
                tipos.add(x)
    return sorted(tipos)


def assinatura(texto):
    """Conjunto de shingles de 5 palavras (crc32) do texto."""
    pal = re.findall(r"\w+", (texto or "").lower())
    return {zlib.crc32(" ".join(pal[i:i + 5]).encode()) for i in range(max(0, len(pal) - 4))}


# ---------------------------------------------------------------- rastreio

def _montar(u, prof, r, no_sitemap):
    """Registro de uma URL a partir da resposta. Só analisa HTML 200 sem redirect."""
    p = {"url": u, "status": r.cadeia[0][0] if r.cadeia else r.status, "status_final": r.status,
         "final": r.final, "saltos": len(r.cadeia), "cadeia": [[s, x] for s, x in r.cadeia],
         "ms": r.ms, "ttfb_ms": r.ttfb_ms, "tipo": r.h("content-type"), "bytes": len(r.corpo),
         "erro": r.erro, "prof": prof, "no_sitemap": no_sitemap, "html": False, "entradas": 0,
         "titulo": None, "descricao": None, "noindex": False, "xnoindex": False, "canonical": None,
         "canonical_proprio": None, "h1": [], "palavras": 0, "kb": 0, "lang": None, "viewport": None,
         "og": {}, "hreflang": [], "jsonld_tipos": [], "scripts_bloq": 0, "meta_refresh": None,
         "imgs": [], "imgs_sem_alt": 0, "imgs_sem_dim": 0, "saidas": set(), "ext": [], "rastreio": [],
         "mixed": False, "texto": "", "hash": None, "shingles": set(), "indexavel": False, "motivo": ""}
    if r.status != 200 or r.cadeia or not r.eh_html():
        return p, []
    a = analisar_html(r.texto, r.final)
    xr = r.h("x-robots-tag").lower()
    imgs = [i for i in a["imagens"] if i["src"] and not i["src"].startswith("data:")]
    destinos, ext, rastreio = [], [], []
    eu = chave(r.final)
    for l in a["links"]:
        h = l["href"]
        if l["interno"]:
            if eh_estatico(h):
                continue
            if urlparse(h).query and PARAM_RASTREIO.search(urlparse(h).query):
                rastreio.append(h)
            d = sem_query(h) if "?" in h and not _INCLUIR_QUERY[0] else h
            if chave(d) != eu:
                destinos.append(d)
        else:
            ext.append(h)
    can = a["canonical"]
    p.update(html=True, titulo=a["title"], descricao=a["description"], noindex=a["noindex"],
             xnoindex="noindex" in xr, canonical=can,
             canonical_proprio=None if not can else chave(can) == eu, h1=a["h1"],
             palavras=a["palavras"], kb=a["kb"], lang=a["lang"], viewport=a["viewport"], og=a["og"],
             hreflang=a["hreflang"], jsonld_tipos=ler_tipos(a["jsonld_objs"]),
             scripts_bloq=a["scripts_bloqueantes"], meta_refresh=a["meta_refresh"], imgs=imgs,
             imgs_sem_alt=sum(1 for i in imgs if i["alt"] is None),
             imgs_sem_dim=sum(1 for i in imgs if not (i["width"] and i["height"])),
             saidas=set(destinos), ext=ext, rastreio=rastreio, texto=a["texto"])
    p["mixed"] = r.final.startswith("https://") and bool(re.search(r"\bsrc\s*=\s*[\"']?http://", r.texto, re.I))
    p["hash"] = hashlib.md5((a["texto"].lower() + str(a["palavras"])).encode()).hexdigest()
    p["shingles"] = assinatura(a["texto"])
    return p, destinos


_INCLUIR_QUERY = [False]


def rastrear(alvo, max_paginas, atraso, ua, incluir_query, ignorar_robots, silencioso=False):
    _INCLUIR_QUERY[0] = incluir_query
    p0 = urlparse(alvo)
    origem = f"{p0.scheme}://{p0.netloc}"
    host = p0.hostname or ""
    inicio = alvo if incluir_query else sem_query(alvo)
    st_rob, _, grupos, sitemaps = ler_robots(origem, ua)
    sm_lista, sm_probs = [], []
    for s in (sitemaps or [origem + "/sitemap.xml"]):
        urls, probs = ler_sitemap(s, ua)
        sm_probs += probs
        for loc, _lm in urls:
            n = normalizar_url(loc)
            if n and mesmo_site(n, host) and not eh_estatico(n):
                n = n if incluir_query else sem_query(n)
                if n not in sm_lista:
                    sm_lista.append(n)
    sm = set(sm_lista)
    paginas, bloqueadas = {}, []
    fila = deque([(inicio, 0)])
    visto = {inicio}
    pend_sm = deque(sm_lista)
    while len(paginas) < max_paginas:
        if fila:
            u, prof = fila.popleft()
        else:
            u = None
            while pend_sm:
                c = pend_sm.popleft()
                if c not in visto:
                    u = c
                    break
            if u is None:
                break
            visto.add(u)
            prof = None
        if not ignorar_robots and not robots_permite(grupos, ua, caminho_robots(u)):
            bloqueadas.append(u)
            continue
        if paginas and atraso:
            time.sleep(atraso)
        r = buscar(u, ua=ua)
        p, destinos = _montar(u, prof, r, u in sm)
        paginas[u] = p
        if len(paginas) % 25 == 0 and not silencioso:
            print(f"  ... {len(paginas)} páginas rastreadas, {len(fila)} na fila")
        filho = None if prof is None else prof + 1
        for d in destinos:
            if d not in visto:
                visto.add(d)
                fila.append((d, filho))
        if r.cadeia and r.status and mesmo_site(r.final, host):
            f = normalizar_url(r.final)
            f = f if (incluir_query or not f) else sem_query(f)
            if f and f not in visto and not eh_estatico(f):
                visto.add(f)
                fila.append((f, prof))
    return paginas, bloqueadas, sm_lista, sm_probs, st_rob


def calcular_entradas_e_indexavel(paginas):
    entradas = defaultdict(set)
    for u, p in paginas.items():
        for d in p["saidas"]:
            entradas[d].add(u)
    for u, p in paginas.items():
        p["entradas"] = len(entradas.get(u, ()))
        if p["status_final"] != 200 or p["status"] != 200:
            p["motivo"] = f"status {p['status'] or p['erro'] or 0}" + (" (redirect)" if p["saltos"] else "")
        elif not p["html"]:
            p["motivo"] = "não é HTML"
        elif p["xnoindex"]:
            p["motivo"] = "X-Robots-Tag noindex"
        elif p["noindex"]:
            p["motivo"] = "meta robots noindex"
        elif p["canonical_proprio"] is False:
            p["motivo"] = "canonical para outra URL"
        else:
            p["indexavel"] = True
    return entradas


# ---------------------------------------------------------------- duplicados

def duplicados_por_campo(lista, extrai):
    grupos = defaultdict(list)
    for p in lista:
        v = (extrai(p) or "").strip().lower()
        if v:
            grupos[v].append(p)
    return {k: v for k, v in grupos.items() if len(v) > 1}


def quase_duplicados(lista):
    """Pares com Jaccard >= 0,9 de shingles. Só compara páginas com nº de palavras parecido."""
    cand = [p for p in lista if p["palavras"] >= 50 and p["shingles"]][:MAX_COMPARAR]
    n = len(cand)
    if n >= 5:  # tira o que se repete na maioria das páginas (menu, rodapé)
        df = defaultdict(int)
        for p in cand:
            for s in p["shingles"]:
                df[s] += 1
        comum_ = {s for s, c in df.items() if c / n > 0.6}
    else:
        comum_ = set()
    conj = {p["url"]: p["shingles"] - comum_ for p in cand}
    cand.sort(key=lambda p: p["palavras"])
    pares = []
    for i, a in enumerate(cand):
        for b in cand[i + 1:]:
            if b["palavras"] > a["palavras"] / 0.8:
                break
            if a["hash"] == b["hash"]:
                continue
            sa, sb = conj[a["url"]], conj[b["url"]]
            if not sa or not sb:
                continue
            j = len(sa & sb) / len(sa | sb)
            if j >= JACCARD_MIN:
                pares.append((a["url"], b["url"], round(j, 3)))
    return pares


# ---------------------------------------------------------------- verificações externas

def verificar_externos(paginas, ua, atraso):
    vistos, res = [], []
    for p in paginas.values():
        for h in p["ext"]:
            if h not in vistos:
                vistos.append(h)
    for h in vistos[:MAX_EXTERNOS]:
        if atraso:
            time.sleep(atraso)
        r = cabeca(h, ua=ua)
        res.append({"url": h, "status": r.status, "erro": r.erro})
    return res


def verificar_imagens(paginas, ua, atraso):
    vistos = []
    for p in paginas.values():
        for i in p["imgs"]:
            if i["src"] not in vistos and i["src"].startswith(("http://", "https://")):
                vistos.append(i["src"])
    res = []
    for s in vistos[:MAX_IMAGENS]:
        if atraso:
            time.sleep(atraso)
        r = cabeca(s, ua=ua, seguir=True)
        ct = r.h("content-type").lower()
        ext = os.path.splitext(urlparse(s).path)[1].lower().lstrip(".")
        fmt = ct.split("/")[-1].split(";")[0].strip() if ct.startswith("image/") else ext
        try:
            tam = int(r.h("content-length") or 0)
        except ValueError:
            tam = 0
        res.append({"url": s, "status": r.status, "bytes": tam, "formato": fmt})
    return res


# ---------------------------------------------------------------- auditoria

def auditar(rel, paginas, bloqueadas, sm_lista, ua, atraso, entradas, https_site):
    todas = list(paginas.values())
    ativas = [p for p in todas if p["html"]]
    conteudo = [p for p in ativas if not p["noindex"] and not p["xnoindex"]]
    por_chave = {}
    for p in todas:
        por_chave.setdefault(chave(p["url"]), p)
    home = chave(next(iter(paginas))) if paginas else ""

    def regra(id, pilar, grav, titulo, afetadas, total, o_que, correcao, esforco="baixo",
              aviso=False, evid=None, unidade="páginas"):
        if total <= 0:
            return
        n = len(afetadas)
        ev = evid or f"{n} de {total} {unidade} {o_que}"
        urls = [x if isinstance(x, str) else x["url"] for x in afetadas]
        rel.add(id, pilar, grav, n == 0, titulo, ev, urls, correcao, esforco, aviso=(aviso and n > 0))

    primeira = todas[0] if todas else None
    if primeira and primeira["status_final"] != 200:
        rel.add("HOME_FORA_DO_AR", "tecnico", "critico", False, "A URL inicial responde 200",
                f"{primeira['url']} deu {primeira['status_final'] or primeira['erro']}", [primeira["url"]],
                "Colocar a página inicial no ar (200) antes de qualquer outra otimização.", "medio")

    # ----- tecnico / critico
    regra("PAGINAS_5XX", "tecnico", "critico", "Nenhuma página interna com erro de servidor (5xx) ou sem resposta",
          [p for p in todas if p["status_final"] >= 500 or (p["status_final"] == 0 and not p["saltos"])],
          len(todas), "com 5xx ou sem resposta", "Ver o log do servidor, corrigir o erro e responder 200.", "medio")

    quebrados, redirs, trackeados = [], [], []
    origens_q, origens_r = set(), set()
    for p in ativas:
        for d in sorted(p["saidas"]):
            rec = paginas.get(d)
            if not rec:
                continue
            if 400 <= rec["status_final"] < 500:
                quebrados.append({"origem": p["url"], "destino": d, "status": rec["status_final"]})
                origens_q.add(p["url"])
            elif rec["saltos"] and rec["status_final"] == 200:
                redirs.append({"origem": p["url"], "destino": d, "status": rec["status"]})
                origens_r.add(p["url"])
        for h in p["rastreio"]:
            trackeados.append({"origem": p["url"], "destino": h, "status": None})
    rel.dados["links_internos_com_problema"] = quebrados + redirs
    fmt = lambda x: f"{x['origem']} -> {x['destino']} [{x['status']}]"  # noqa: E731
    regra("LINKS_PARA_4XX", "tecnico", "critico", "Nenhum link interno aponta para página 4xx",
          [fmt(x) for x in quebrados], len(ativas), "", "Corrigir o link ou restaurar a página (ou redirecionar 301 para a mais próxima).",
          evid=f"{len(quebrados)} links para {len({x['destino'] for x in quebrados})} URLs 4xx, vindos de {len(origens_q)} de {len(ativas)} páginas")

    sm_busc = [paginas[u] for u in sm_lista if u in paginas]
    sm_prob = []
    for p in sm_busc:
        m = []
        if p["saltos"]:
            m.append("redireciona")
        elif p["status_final"] != 200:
            m.append(f"status {p['status_final']}")
        if p["noindex"] or p["xnoindex"]:
            m.append("noindex")
        if p["canonical_proprio"] is False:
            m.append("canonical para outra URL")
        if m:
            sm_prob.append(f"{p['url']} ({', '.join(m)})")
    regra("SITEMAP_NAO_200", "tecnico", "critico", "Todas as URLs do sitemap dão 200, indexáveis e canônicas",
          sm_prob, len(sm_busc), "do sitemap com problema", "Tirar do sitemap o que não é 200 indexável e canônico (ou corrigir a página).",
          unidade="URLs")

    regra("REDIRECT_CADEIA", "tecnico", "critico", "Sem loop nem cadeia de redirect (mais de 1 salto)",
          [p for p in todas if p["saltos"] > 1], len(todas), "com cadeia de redirect ou loop",
          "Apontar o link/redirect direto para o destino final (1 salto só) e desfazer loops.")

    ruim_can = []
    cache_can = {}
    for p in ativas:
        c = p["canonical"]
        if not c or not mesmo_site(c, urlparse(p["url"]).hostname or "") or p["canonical_proprio"]:
            continue
        rec = por_chave.get(chave(c))
        if rec:
            ok = rec["status_final"] == 200 and not rec["saltos"]
        else:
            if c not in cache_can and len(cache_can) < 30:
                if atraso:
                    time.sleep(atraso)
                cache_can[c] = cabeca(c, ua=ua).status
            ok = cache_can.get(c, 200) == 200
        if not ok:
            ruim_can.append(p)
    regra("CANONICAL_QUEBRADO", "tecnico", "critico", "Canonical sempre aponta para URL que dá 200",
          ruim_can, len(ativas), "com canonical para URL que não dá 200", "Apontar o canonical para a URL final, indexável e com status 200.")

    internas = [p for p in ativas if chave(p["url"]) != home]
    para_home = [p for p in internas if p["canonical"] and chave(p["canonical"]) == home]
    massa = len(internas) >= 3 and len(para_home) / len(internas) > 0.5
    regra("CANONICAL_HOME_MASSA", "tecnico", "critico", "Páginas internas não têm canonical para a home",
          para_home if massa else [], len(internas) if len(internas) >= 3 else 0,
          "com canonical para a home (sinal de SPA ou tema mal configurado)",
          "Cada página precisa de canonical autorreferente; revisar o plugin/tema ou o roteamento do SPA.")

    pouco = [p for p in ativas if p["palavras"] < 50]
    regra("CASCA_VAZIA", "tecnico", "critico", "O HTML entregue tem texto (não é casca vazia de SPA)",
          pouco if (len(ativas) >= 3 and len(pouco) / len(ativas) > 0.5) else [],
          len(ativas) if len(ativas) >= 3 else 0, "com menos de 50 palavras no HTML cru",
          "Entregar o conteúdo no HTML (SSR/pré-render); Google e IAs leem pouco JavaScript.", "alto")

    ph = []
    for p in conteudo:
        if p["canonical_proprio"] is False:
            continue
        m_slug = PLACEHOLDER.search(urlparse(p["url"]).path)
        m_tit = PLACEHOLDER.search(p["titulo"] or "")
        m_txt = PLACEHOLDER.search(p["texto"])
        forte = bool(m_txt and m_txt.group(2).lower() in FORTES)
        if m_slug or m_tit or forte:
            ph.append(p)
    regra("PLACEHOLDER_INDEXAVEL", "tecnico", "critico", "Nenhuma página indexável com texto de teste ou placeholder",
          ph, len(conteudo), "indexáveis com placeholder (slug, título ou texto)",
          "Despublicar, pôr noindex ou preencher a página com o conteúdo real.")

    # ----- tecnico / importante
    noi = [p for p in ativas if p["noindex"] or p["xnoindex"]]
    regra("NOINDEX_LINKADO", "tecnico", "importante", "Páginas muito linkadas (3+ entradas) não estão em noindex",
          [p for p in noi if p["entradas"] >= 3], len(noi), "em noindex mas muito linkadas",
          "Tirar o noindex se a página deve ranquear; senão, parar de linkar no menu.", unidade="páginas noindex")
    regra("CANONICAL_AUSENTE", "tecnico", "importante", "Todas as páginas têm canonical",
          [p for p in conteudo if not p["canonical"]], len(conteudo), "sem canonical",
          "Adicionar <link rel=\"canonical\"> autorreferente em cada página.")
    regra("CANONICAL_OUTRO_HOST", "tecnico", "importante", "Canonical aponta para o próprio site",
          [p for p in ativas if p["canonical"] and not mesmo_site(p["canonical"], urlparse(p["url"]).hostname or "")],
          len(ativas), "com canonical para outro domínio", "Apontar o canonical para o domínio do site (a menos que seja conteúdo sindicado de propósito).")
    if not massa:
        regra("CANONICAL_DIVERGENTE", "tecnico", "importante", "Canonical é autorreferente",
              [p for p in ativas if p["canonical_proprio"] is False
               and mesmo_site(p["canonical"], urlparse(p["url"]).hostname or "")],
              len(ativas), "com canonical para outra URL do site",
              "Se a página deve ranquear, apontar o canonical para ela mesma; senão, tirar do menu e do sitemap.")
    regra("LINKS_PARA_REDIRECT", "tecnico", "importante", "Links internos apontam direto para o destino final (sem redirect)",
          [fmt(x) for x in redirs], len(ativas), "", "Trocar o href pelo destino final do redirect.",
          evid=f"{len(redirs)} links para {len({x['destino'] for x in redirs})} URLs com redirect, vindos de {len(origens_r)} de {len(ativas)} páginas")
    orfas = [p for p in todas if p["no_sitemap"] and p["prof"] is None and p["status_final"] == 200]
    regra("PAGINAS_ORFAS", "tecnico", "importante", "Toda página do sitemap recebe link interno",
          orfas, len([p for p in todas if p["no_sitemap"] and p["status_final"] == 200]), "do sitemap sem nenhum link a partir da home",
          "Linkar a página no menu, em hubs ou em textos relacionados (ou tirar do sitemap se não importa).", unidade="URLs")
    regra("PROFUNDIDADE_ALTA", "tecnico", "importante", "Nenhuma página a mais de 3 cliques da home",
          [p for p in ativas if p["prof"] is not None and p["prof"] > 3], len(ativas), "a mais de 3 cliques da home",
          "Aproximar do menu: hubs por tema, links em páginas fortes, breadcrumbs.", "medio")

    com_hl = [p for p in ativas if p["hreflang"]]
    hl_sem_volta, hl_ruim, extra = [], [], {}
    for p in com_hl:
        for lang, d in p["hreflang"]:
            if chave(d) == chave(p["url"]):
                continue
            rec = por_chave.get(chave(d))
            if rec:
                if rec["status_final"] != 200 or rec["saltos"]:
                    hl_ruim.append(f"{p['url']} -> {d} [{lang}]")
                elif rec["html"] and not any(chave(u) == chave(p["url"]) for _, u in rec["hreflang"]):
                    hl_sem_volta.append(f"{p['url']} -> {d} [{lang}]")
            else:
                if d not in extra and len(extra) < 20:
                    if atraso:
                        time.sleep(atraso)
                    extra[d] = cabeca(d, ua=ua).status
                if extra.get(d, 200) != 200:
                    hl_ruim.append(f"{p['url']} -> {d} [{lang}]")
    regra("HREFLANG_SEM_RETORNO", "tecnico", "importante", "Hreflang tem retorno em todas as versões",
          hl_sem_volta, len(com_hl), "com hreflang sem link de volta", "Cada versão deve listar todas as outras e a si mesma.")
    regra("HREFLANG_NAO_200", "tecnico", "importante", "Hreflang aponta só para URLs 200",
          hl_ruim, len(com_hl), "com hreflang para URL que não dá 200", "Corrigir as URLs do hreflang para o destino final com 200.")
    if https_site:
        regra("MIXED_CONTENT", "tecnico", "importante", "Sem conteúdo misto (http dentro de página https)",
              [p for p in ativas if p["mixed"]], len(ativas), "carregam recurso via http://", "Trocar http:// por https:// nos src (imagens, scripts, iframes).")
    regra("META_REFRESH", "tecnico", "importante", "Nenhuma página usa meta refresh",
          [p for p in ativas if p["meta_refresh"]], len(ativas), "com meta refresh", "Trocar por redirect 301 no servidor.")
    regra("LANG_AUSENTE", "tecnico", "importante", "Todas as páginas declaram o idioma (html lang)",
          [p for p in conteudo if not p["lang"]], len(conteudo), "sem atributo lang", "Adicionar <html lang=\"pt-BR\">.")
    regra("VIEWPORT_AUSENTE", "tecnico", "importante", "Todas as páginas têm meta viewport",
          [p for p in conteudo if not p["viewport"]], len(conteudo), "sem meta viewport",
          "Adicionar <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">.")

    feias = []
    for p in todas:
        pa = urlparse(p["url"])
        if (re.search(r"[A-Z]", pa.path) or "_" in pa.path or " " in pa.path or "%20" in pa.path
                or len(p["url"]) > 115):
            feias.append(p)
    regra("URLS_FEIAS", "tecnico", "menor", "URLs limpas (minúsculas, hífen, até 115 caracteres)",
          feias, len(todas), "com maiúscula, underscore, espaço ou mais de 115 caracteres",
          "Usar slugs em minúsculas com hífen e redirecionar 301 as antigas.", "medio")
    regra("PARAMETROS_LINKADOS", "tecnico", "menor", "Links internos sem parâmetros de sessão ou rastreamento",
          [f"{x['origem']} -> {x['destino']}" for x in trackeados], len(ativas), "",
          "Remover utm_/gclid/sessionid dos links internos (use eventos para medir cliques).",
          evid=f"{len(trackeados)} links internos com parâmetro de rastreio em {len({x['origem'] for x in trackeados})} de {len(ativas)} páginas")

    regra("ROBOTS_BLOQUEIA_URLS", "tecnico", "info", "URLs bloqueadas pelo robots.txt (não rastreadas)",
          bloqueadas, 1 if bloqueadas else 0, "", "Conferir se o bloqueio é intencional.", aviso=True,
          evid=f"{len(bloqueadas)} URLs encontradas e bloqueadas pelo robots.txt")

    # ----- conteudo
    regra("TITULO_AUSENTE", "conteudo", "importante", "Todas as páginas têm título",
          [p for p in conteudo if not p["titulo"]], len(conteudo), "sem <title>", "Escrever um título único com o termo principal da página.")
    com_tit = [p for p in conteudo if p["titulo"]]
    g = duplicados_por_campo(com_tit, lambda p: p["titulo"])
    regra("TITULO_DUPLICADO", "conteudo", "importante", "Títulos únicos entre as páginas",
          [p for v in g.values() for p in v], len(com_tit), f"compartilham título repetido ({len(g)} grupos)",
          "Dar a cada página um título próprio, com o tema específico dela.")
    regra("TITULO_TAMANHO", "conteudo", "menor", "Títulos entre 25 e 65 caracteres",
          [p for p in com_tit if len(p["titulo"]) > 65 or len(p["titulo"]) < 25], len(com_tit),
          "com título fora de 25-65 caracteres", "Ajustar para 25-65 caracteres, termo principal no começo.")
    regra("DESCRICAO_AUSENTE", "conteudo", "importante", "Todas as páginas têm meta description",
          [p for p in conteudo if not p["descricao"]], len(conteudo), "sem meta description", "Escrever uma descrição de 70-165 caracteres com benefício e chamada.")
    com_desc = [p for p in conteudo if p["descricao"]]
    g = duplicados_por_campo(com_desc, lambda p: p["descricao"])
    regra("DESCRICAO_DUPLICADA", "conteudo", "importante", "Descrições únicas entre as páginas",
          [p for v in g.values() for p in v], len(com_desc), f"compartilham descrição repetida ({len(g)} grupos)",
          "Escrever uma descrição própria para cada página.")
    regra("DESCRICAO_TAMANHO", "conteudo", "menor", "Descrições entre 70 e 165 caracteres",
          [p for p in com_desc if not 70 <= len(p["descricao"]) <= 165], len(com_desc),
          "com descrição fora de 70-165 caracteres", "Ajustar o tamanho para não ser cortada nem ficar vazia de informação.")
    regra("H1_AUSENTE", "conteudo", "importante", "Todas as páginas têm H1",
          [p for p in conteudo if not p["h1"]], len(conteudo), "sem H1", "Colocar um H1 com o tema da página.")
    regra("H1_MULTIPLO", "conteudo", "menor", "Uma única H1 por página",
          [p for p in conteudo if len(p["h1"]) > 1], len(conteudo), "com mais de um H1", "Deixar um H1 só e rebaixar os demais para H2.")
    com_h1 = [p for p in conteudo if p["h1"]]
    g = duplicados_por_campo(com_h1, lambda p: p["h1"][0])
    regra("H1_DUPLICADO", "conteudo", "menor", "H1 único entre as páginas",
          [p for v in g.values() for p in v], len(com_h1),
          f"compartilham H1 repetido ({len(g)} grupos)", "Dar a cada página um H1 específico.")
    finas = [p for p in conteudo if p["canonical_proprio"] is not False and p["palavras"] < 300
             and chave(p["url"]) != home and not CONTATO.search(urlparse(p["url"]).path)]
    base_fina = [p for p in conteudo if chave(p["url"]) != home and not CONTATO.search(urlparse(p["url"]).path)]
    regra("CONTEUDO_FINO", "conteudo", "menor", "Páginas com pelo menos 300 palavras",
          finas, len(base_fina), "com menos de 300 palavras", "Aprofundar (dúvidas, provas, exemplos, preços) ou juntar com outra página.", "alto")

    exatos = duplicados_por_campo([p for p in conteudo if p["palavras"] >= 20], lambda p: p["hash"])
    regra("DUPLICADO_EXATO", "conteudo", "importante", "Sem páginas com texto idêntico",
          [p for v in exatos.values() for p in v], len([p for p in conteudo if p["palavras"] >= 20]),
          f"com texto idêntico a outra ({len(exatos)} grupos)",
          "Consolidar numa página só (301) ou reescrever; usar canonical quando a cópia é necessária.", "medio")
    pares = quase_duplicados(conteudo)
    nd = []
    for a, b, _ in pares:
        for x in (a, b):
            if x not in nd:
                nd.append(x)
    regra("QUASE_DUPLICADO", "conteudo", "importante", "Sem páginas quase idênticas (90% ou mais)",
          nd, len([p for p in conteudo if p["palavras"] >= 50][:MAX_COMPARAR]), f"quase idênticas a outra ({len(pares)} pares)",
          "Diferenciar o texto de cada página (cidade, serviço, caso real) ou consolidar.", "alto")
    rel.dados["duplicados"] = {"exatos": [[p["url"] for p in v] for v in exatos.values()],
                               "quase": [{"a": a, "b": b, "jaccard": j} for a, b, j in pares]}
    regra("IMAGENS_SEM_ALT", "conteudo", "menor", "Todas as imagens têm atributo alt",
          [p for p in conteudo if p["imgs_sem_alt"]], len([p for p in conteudo if p["imgs"]]),
          "com imagem sem alt", "Descrever cada imagem útil em alt (alt vazio só para decorativas).",
          evid=f"{sum(p['imgs_sem_alt'] for p in conteudo)} imagens sem alt em {len([p for p in conteudo if p['imgs_sem_alt']])} de {len([p for p in conteudo if p['imgs']])} páginas com imagem")
    regra("SEM_LINKS_SAIDA", "conteudo", "menor", "Toda página tem links internos de saída",
          [p for p in conteudo if not p["saidas"]], len(conteudo), "sem nenhum link interno de saída",
          "Linkar para páginas relacionadas e para o contato/serviço principal.")

    # ----- links externos
    ext = verificar_externos(paginas, ua, atraso)
    rel.dados["links_externos_verificados"] = ext
    qext = [e for e in ext if (e["status"] == 0 or e["status"] >= 400) and e["status"] not in BLOQUEIO_ANTIROBO]
    regra("LINKS_EXTERNOS_QUEBRADOS", "tecnico", "menor", "Links externos (amostra) respondem",
          [f"{e['url']} [{e['status'] or 'sem resposta'}]" for e in qext], len(ext), "da amostra quebrados (4xx/5xx/sem resposta)",
          "Atualizar ou remover os links que não abrem mais.", unidade="links externos")

    # ----- velocidade
    regra("HTML_PESADO", "velocidade", "menor", "HTML de cada página abaixo de 150 KB",
          [p for p in ativas if p["kb"] > 150], len(ativas), "com HTML acima de 150 KB", "Reduzir HTML/JSON embutido e CSS/JS inline.", "medio")
    tt = [p["ttfb_ms"] for p in ativas]
    if tt:
        media = sum(tt) / len(tt)
        rel.add("TTFB_ALTO", "velocidade", "importante", media <= 800, "TTFB médio até 800 ms",
                f"média de {int(media)} ms em {len(tt)} páginas",
                [p["url"] for p in sorted(ativas, key=lambda p: -p["ttfb_ms"]) if p["ttfb_ms"] > 800] if media > 800 else [],
                "Ativar cache de página, revisar hospedagem/PHP/banco.", "medio")
    regra("SCRIPTS_BLOQUEANTES", "velocidade", "menor", "No máximo 3 scripts bloqueantes no head",
          [p for p in ativas if p["scripts_bloq"] > 3], len(ativas), "com mais de 3 scripts bloqueantes no head", "Adicionar defer/async ou mover para o fim do body.")
    regra("IMAGENS_SEM_DIMENSOES", "velocidade", "menor", "Imagens com width e height (evita salto de layout)",
          [p for p in conteudo if p["imgs_sem_dim"]], len([p for p in conteudo if p["imgs"]]),
          "com imagem sem width/height", "Declarar width e height (ou aspect-ratio) em toda <img>.",
          evid=f"{sum(p['imgs_sem_dim'] for p in conteudo)} imagens sem width/height em {len([p for p in conteudo if p['imgs_sem_dim']])} de {len([p for p in conteudo if p['imgs']])} páginas com imagem")
    ims = verificar_imagens(paginas, ua, atraso)
    rel.dados["imagens_verificadas"] = ims
    ok_ims = [i for i in ims if i["status"] == 200]
    regra("IMAGENS_PESADAS", "velocidade", "importante", "Imagens (amostra) abaixo de 200 KB",
          [f"{i['url']} ({i['bytes'] // 1024} KB)" for i in ok_ims if i["bytes"] > PESADA_BYTES], len(ok_ims),
          "da amostra acima de 200 KB", "Comprimir e redimensionar para o tamanho exibido; servir em WebP/AVIF.", unidade="imagens")
    regra("IMAGENS_FORMATO", "velocidade", "menor", "Imagens (amostra) em WebP ou AVIF",
          [i["url"] for i in ok_ims if i["formato"] not in ("webp", "avif", "svg+xml", "svg", "x-icon", "ico", "vnd.microsoft.icon")],
          len(ok_ims), "da amostra fora de WebP/AVIF", "Converter JPG/PNG para WebP ou AVIF.", aviso=True, unidade="imagens")

    # ----- geo
    regra("SEM_JSONLD", "geo", "menor", "Páginas com dados estruturados (JSON-LD)",
          [p for p in conteudo if not p["jsonld_tipos"]], len(conteudo), "sem JSON-LD",
          "Adicionar schema (Organization/LocalBusiness na home, Service/Article nas internas).", "medio")
    regra("OG_AUSENTE", "geo", "menor", "Open Graph (og:title e og:image) nas páginas",
          [p for p in conteudo if not (p["og"].get("og:title") and p["og"].get("og:image"))], len(conteudo),
          "sem og:title ou og:image", "Adicionar as metatags Open Graph (também ajudam nos resumos de IA e compartilhamento).")


# ---------------------------------------------------------------- saídas

COLUNAS_CSV = ["url", "status", "final", "saltos", "ms", "ttfb_ms", "profundidade", "entradas", "saidas_internas",
               "indexavel", "motivo_nao_indexavel", "canonical", "canonical_proprio", "titulo", "titulo_len",
               "descricao_len", "h1_qtd", "h1", "palavras", "kb", "lang", "jsonld_tipos", "imagens_sem_alt", "no_sitemap"]


def gravar_csv(caminho, paginas):
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(COLUNAS_CSV)
        for p in paginas.values():
            cp = "" if p["canonical_proprio"] is None else int(p["canonical_proprio"])
            w.writerow([p["url"], p["status"], p["final"], p["saltos"], p["ms"], p["ttfb_ms"],
                        "" if p["prof"] is None else p["prof"], p["entradas"], len(p["saidas"]),
                        int(p["indexavel"]), p["motivo"], p["canonical"] or "", cp, p["titulo"] or "",
                        len(p["titulo"] or ""), len(p["descricao"] or ""), len(p["h1"]),
                        p["h1"][0] if p["h1"] else "", p["palavras"], p["kb"], p["lang"] or "",
                        ",".join(p["jsonld_tipos"]), p["imgs_sem_alt"], int(p["no_sitemap"])])


def executar(alvo, max_paginas=200, atraso=0.3, ua="navegador", incluir_query=False, ignorar_robots=False, silencioso=False):
    """Rastreia e audita. Devolve (Relatorio, paginas)."""
    alvo = normalizar_alvo(alvo)
    agente = UAS.get(ua, ua)
    rel = Relatorio("rastreio", alvo, silencioso=silencioso)
    if not silencioso:
        print(f"Rastreando {alvo} (até {max_paginas} páginas, UA {ua})")
    paginas, bloqueadas, sm_lista, sm_probs, st_rob = rastrear(
        alvo, max_paginas, atraso, agente, incluir_query, ignorar_robots, silencioso)
    entradas = calcular_entradas_e_indexavel(paginas)
    auditar(rel, paginas, bloqueadas, sm_lista, agente, atraso, entradas, alvo.startswith("https://"))
    cods = defaultdict(int)
    for p in paginas.values():
        cods[str(p["status"])] += 1
    profs = [p["prof"] for p in paginas.values() if p["prof"] is not None]
    rel.dados.update({
        "total_paginas": len(paginas), "status": dict(sorted(cods.items())),
        "profundidade_maxima": max(profs) if profs else None,
        "paginas": [{"url": p["url"], "status": p["status"], "titulo": p["titulo"], "palavras": p["palavras"],
                     "profundidade": p["prof"], "entradas": p["entradas"], "indexavel": p["indexavel"]}
                    for p in paginas.values()],
        "bloqueadas_robots": bloqueadas, "urls_no_sitemap": len(sm_lista), "problemas_sitemap": sm_probs,
        "robots_status": st_rob})
    return rel, paginas


def main(argv=None):
    utf8()
    ap = argparse.ArgumentParser(description="Rastreio do site com auditoria on-page por URL.")
    ap.add_argument("url")
    ap.add_argument("--max-paginas", type=int, default=200)
    ap.add_argument("--atraso", type=float, default=0.3, help="segundos entre requisições")
    ap.add_argument("--ua", choices=sorted(UAS), default="navegador")
    ap.add_argument("--json", help="grava o relatório no contrato comum")
    ap.add_argument("--csv", help="grava uma linha por URL")
    ap.add_argument("--ignorar-robots", action="store_true")
    ap.add_argument("--incluir-query", action="store_true", help="trata URLs com ?query como páginas distintas")
    a = ap.parse_args(argv)
    rel, paginas = executar(a.url, a.max_paginas, a.atraso, a.ua, a.incluir_query, a.ignorar_robots)
    if a.csv:
        gravar_csv(a.csv, paginas)
        print(f"CSV salvo em {a.csv}")
    rel.salvar(a.json)
    rel.imprimir_placar()
    return 0


if __name__ == "__main__":
    sys.exit(main())
