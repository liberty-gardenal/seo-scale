#!/usr/bin/env python3
"""Sonda SEO (pilares Técnico, GEO, Velocidade e Medição, na home e em uma amostra de páginas).

Lê o site como o Google e as IAs leem: HTML cru, sem JavaScript.
Uso:
  python sonda.py https://dominio.com.br [--extra URL ...] [--json saida.json]
Imprime cada checagem como OK/FALHA/AVISO e o placar passa/total (nota ponderada por gravidade).
Só faz GET e HEAD públicos (e uma leitura da lista de sitemaps no Search Console, se as
credenciais SEO_GOOGLE_* ou um token de `gsc.py auth` estiverem disponíveis); não altera nada no site nem no Search Console.

Checagens de um caso real de serviço B2B: URLs do sitemap que não dão 200, página de teste/placeholder
indexável (slug ou título com "teste", "a-confirmar", "lorem"), Cache-Control ausente em estático
com hash e sitemap nunca enviado ao Search Console. llms.txt é só informativo e não entra na nota.
Opções: --max-sitemap N (padrão 150 URLs testadas), --sem-gsc.

Saída JSON no contrato de `comum.Relatorio` (ids estáveis em MAIÚSCULAS, pilar, gravidade, correção).
Variantes de host (http/www) só são testadas em domínio de verdade: em IP ou localhost viram aviso.
"""
import argparse
import os
import random
import re
import string
import sys
import time
from urllib.parse import urljoin, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import comum  # noqa: E402


def eh_host_local(host):
    """True para IP ou localhost: não há variantes http/www para testar."""
    h = (host or "").split(":")[0].lower()
    return h == "localhost" or h.startswith("[") or bool(re.match(r"^\d+\.\d+\.\d+\.\d+$", h))


def indexavel(r, fatos):
    return not fatos["noindex"] and "noindex" not in r.h("x-robots-tag").lower()


def links_internos(fatos, oficial):
    out = set()
    for l in fatos["links"]:
        if comum.eh_estatico(l["href"]) or not l["interno"]:
            continue
        if urlparse(l["href"]).netloc == oficial:
            out.add(l["href"].split("?")[0])
    return out


def sitemap_enviado(base_host):
    """(estado, texto). estado: 'ok' | 'falha' | 'aviso'. Lê o Search Console se houver credencial de leitura."""
    try:
        import gsc
        if not gsc.credencial_env() and not os.path.exists(gsc.caminho_token()):
            return "aviso", "sem credencial do Search Console no ambiente (SEO_GOOGLE_* ou gsc.py auth): confira o envio na interface"
        dom = gsc.limpar_dominio(base_host)
        melhor, _ = gsc.achar(dom, gsc.listar_sites())
        if not melhor or melhor[1] not in gsc.COM_ACESSO:
            return "aviso", f"sem acesso à propriedade de {dom} na conta autorizada: confira o envio na interface"
        lista = gsc.api("GET", f"{gsc.WM}/sites/{gsc.q(melhor[0])}/sitemaps").get("sitemap", [])
        if not lista:
            return "falha", f"{melhor[0]}: nenhum sitemap enviado"
        return "ok", "; ".join(f"{x['path']} (erros {x.get('errors', 0)})" for x in lista)
    except Exception as e:
        return "aviso", f"não consegui ler o Search Console ({str(e)[:80]})"


def id_bot(nome):
    return "BOT_" + re.sub(r"[^A-Z0-9]+", "_", nome.upper()).strip("_")


def executar(base, extra=(), max_sitemap=150, sem_gsc=False, silencioso=False):
    """Roda todas as checagens e devolve o Relatorio."""
    R = comum.Relatorio("sonda", base, silencioso=silencioso)
    r = comum.buscar(base)
    R.add("HOME_200", "tecnico", "critico", r.status == 200, "Home responde 200",
          f"{r.status or r.erro} em {r.final}", [base],
          "Fazer a home responder 200 direto (sem erro de servidor, TLS ou loop de redirect).", "medio")
    if r.status != 200:
        return R
    final = r.final
    oficial = urlparse(final).netloc
    origem = f"{urlparse(final).scheme}://{oficial}"
    home = comum.analisar_html(r.texto, final)

    # Endereço: variantes de host em um 301 só
    if eh_host_local(oficial):
        R.add("HOST_VARIANTE", "tecnico", "critico", True, "Variantes de host (http/www): não testadas em IP/localhost",
              oficial, aviso=True)
    else:
        nu = oficial[4:] if oficial.startswith("www.") else oficial
        ruins, vistos = [], []
        for v in sorted({f"http://{nu}/", f"http://www.{nu}/", f"https://{nu}/", f"https://www.{nu}/"}):
            if urlparse(v).netloc == oficial and v.startswith("https"):
                continue
            rv = comum.buscar(v, seguir=False)
            loc = rv.h("location")
            dest = urljoin(v, loc) if loc else ""
            ok = rv.status in (301, 308) and urlparse(dest).netloc == oficial and dest.startswith("https")
            vistos.append(f"{v} {rv.status} → {loc or '-'}")
            if not ok:
                ruins.append(v)
        R.add("HOST_VARIANTE", "tecnico", "critico", not ruins,
              "Variantes http/www → 1 redirect permanente para o endereço oficial",
              "; ".join(vistos), ruins,
              "No servidor/CDN, redirecionar (301) http e a variante www/sem-www direto para o endereço oficial em https, em um salto só.", "baixo")

    # Página: leitura sem JavaScript
    t = home["title"] or ""
    R.add("TITULO_HOME", "conteudo", "importante", bool(t) and len(t) <= 65, "Título presente e até 65 caracteres",
          f"{len(t)} car.: {t}", [final], "Escrever um título único de até 65 caracteres com o serviço e a cidade/marca.", "baixo")
    dl = len(home["description"] or "")
    R.add("DESCRICAO_HOME", "conteudo", "importante", 70 <= dl <= 165, "Descrição entre 70 e 165 caracteres",
          f"{dl} car.", [final], "Escrever a meta description (70 a 165 caracteres) com a promessa e uma chamada.", "baixo")
    can = home["canonical"]
    R.add("CANONICAL_HOST", "tecnico", "importante", bool(can) and urlparse(can).netloc == oficial,
          "Canonical com o host oficial", can or "sem canonical", [final],
          "Declarar <link rel=\"canonical\"> apontando para o endereço oficial (mesmo host e https).", "baixo")
    R.add("H1_UNICO", "conteudo", "importante", len(home["h1"]) == 1, "Um H1 só no HTML",
          f"{len(home['h1'])} H1", [final], "Deixar exatamente um H1 por página, descrevendo o assunto.", "baixo")
    R.add("HTML_PROPRIO_HOME", "tecnico", "critico", home["palavras"] >= 150,
          "Texto real no HTML sem JavaScript (não é casca vazia)",
          f"{home['palavras']} palavras, {home['kb']} KB", [final],
          "Entregar o conteúdo já no HTML (renderização no servidor ou estático), não só via JavaScript.", "alto")
    R.add("HTML_TAMANHO", "velocidade", "menor", home["kb"] <= 150, "HTML até ~150 KB",
          f"{home['kb']} KB", [final], "Reduzir o HTML da home (CSS/JS inline, marcação repetida).", "medio",
          aviso=home["kb"] > 150)

    # Dados estruturados
    blob = " ".join(home["jsonld"])
    erros_ld = home["jsonld_erros"]
    R.add("JSONLD_PRESENTE", "geo", "importante", bool(home["jsonld_objs"]), "JSON-LD presente e válido",
          f"{len(home['jsonld'])} bloco(s)" + (f", {len(erros_ld)} com JSON inválido ({erros_ld[0]})" if erros_ld else ""),
          [final], "Publicar JSON-LD (Organization/LocalBusiness) na home e validar o JSON (schema.py).", "medio")
    tipos = sorted(set(re.findall(r'"@type"\s*:\s*"([^"]+)"', blob)))
    R.add("JSONLD_ID", "geo", "menor", '"@id"' in blob, "Entidade com @id",
          ", ".join(tipos) or "sem tipos", [final],
          "Dar um @id estável (URL#organization) à entidade para ligar as páginas ao mesmo negócio.", "baixo")

    # 404 real
    rnd = "/" + "".join(random.choices(string.ascii_lowercase, k=16))
    r4 = comum.buscar(origem + rnd)
    R.add("ERRO_404", "tecnico", "critico", r4.status in (404, 410), "URL inventada responde 404",
          f"{r4.status} em {r4.final}", [origem + rnd],
          "Configurar o servidor para devolver status 404 de verdade nas URLs inexistentes (evitar soft 404).", "medio")

    # robots.txt
    rr = comum.buscar(origem + "/robots.txt")
    robots = rr.texto if rr.status == 200 else ""
    R.add("ROBOTS_200", "tecnico", "importante", rr.status == 200, "robots.txt responde 200", str(rr.status or rr.erro),
          [origem + "/robots.txt"], "Publicar um robots.txt na raiz (pode ser permissivo).", "baixo")
    linhas_sm = re.findall(r"(?im)^\s*sitemap:\s*(\S+)", robots)
    sitemaps = [u for u in linhas_sm if comum.url_valida(u)]
    invalidas = [u for u in linhas_sm if u not in sitemaps]
    R.add("ROBOTS_SITEMAP", "tecnico", "importante", bool(sitemaps) and not invalidas, "robots.txt aponta o sitemap com URL absoluta",
          (", ".join(linhas_sm) or "sem linha Sitemap") + (f" (sem URL absoluta válida: {', '.join(invalidas)})" if invalidas else ""),
          [origem + "/robots.txt"],
          "Acrescentar ao robots.txt a linha 'Sitemap: https://dominio/sitemap.xml' (URL completa; o Google ignora caminho relativo).", "baixo")
    if re.search(r"ai-input\s*=\s*no", robots, re.I):
        R.add("CONTENT_SIGNAL", "geo", "importante", False, "Content-Signal não proíbe uso por IA",
              "ai-input=no (robots gerenciado por CDN?)", [origem + "/robots.txt"],
              "Revisar o Content-Signal do robots.txt (muitas vezes injetado pela CDN) e permitir ai-input se a meta é ser citado.", "baixo")

    # Sitemap
    sm_url = sitemaps[0] if sitemaps else origem + "/sitemap.xml"
    rs = comum.buscar(sm_url)
    is_xml = bool(re.search(r"<(urlset|sitemapindex)", rs.texto if rs.status == 200 else ""))
    R.add("SITEMAP_XML", "tecnico", "critico", rs.status == 200 and is_xml, "Sitemap abre e é XML de verdade",
          f"{rs.status or rs.erro} {sm_url}", [sm_url],
          "Gerar um sitemap.xml válido e publicá-lo no endereço indicado no robots.txt.", "medio")
    locs = []
    if rs.status == 200 and is_xml:
        locs = [u for u, _ in comum.ler_sitemap(sm_url)[0]]
    amostra = [u for u in locs if urlparse(u).path not in ("", "/")][:5] + [urljoin(base.rstrip("/") + "/", e) for e in extra]
    paginas = {}
    if amostra:
        falhas, linhas = [], []
        for u in amostra:
            ru = comum.buscar(u)
            f = comum.analisar_html(ru.texto, ru.final) if ru.status == 200 else {}
            paginas[u] = (ru, f)
            ok = ru.status == 200 and f.get("canonical") and f.get("canonical") != can and f.get("title") != home["title"]
            linhas.append(f"{urlparse(u).path}: {ru.status}, título: {(f.get('title') or '-')[:60]}, canonical: {f.get('canonical') or '-'}")
            if not ok:
                falhas.append(u)
        R.add("HTML_PROPRIO_INTERNA", "tecnico", "critico", not falhas,
              f"Páginas internas com HTML próprio (título e canonical próprios): {len(amostra) - len(falhas)}/{len(amostra)}",
              " | ".join(linhas), falhas,
              "Cada página precisa devolver no HTML bruto o próprio título e canonical (hoje repete a home ou falha).", "alto")
    else:
        R.add("HTML_PROPRIO_INTERNA", "tecnico", "critico", False, "Sitemap tem URLs internas para amostrar",
              "nenhuma <loc> interna", [sm_url], "Listar no sitemap as páginas internas indexáveis.", "medio")

    # Sitemap: toda URL listada precisa dar 200 (sem redirect, sem 404)
    if locs:
        ruins = []
        for u in locs[:max_sitemap]:
            ru = comum.cabeca(u)
            if ru.status != 200:
                ruins.append((u, ru.status))
            time.sleep(0.05)
        extra_t = (f" (testadas {min(len(locs), max_sitemap)} de {len(locs)})" if len(locs) > max_sitemap
                   else f" ({len(locs)} testadas)")
        R.add("SITEMAP_200", "tecnico", "critico", not ruins, "Todas as URLs do sitemap dão 200" + extra_t,
              "; ".join(f"{s} {u}" for u, s in ruins[:5]) + (f" e mais {len(ruins) - 5}" if len(ruins) > 5 else ""),
              [u for u, _ in ruins], "Tirar do sitemap as URLs que redirecionam ou dão erro, ou corrigi-las.", "baixo")

    # Página de teste/placeholder indexável (slug ou título), inclusive as só linkadas e fora do sitemap
    candidatas = set(locs[:max_sitemap]) | links_internos(home, oficial)
    for u in list(amostra)[:3]:
        ru, f = paginas.get(u, (None, None))
        if ru is not None and f:
            candidatas |= links_internos(f, oficial)
    suspeitas = []
    for u in sorted(candidatas):
        if comum.PLACEHOLDER.search(urlparse(u).path.replace("/", "-")):
            ru = comum.buscar(u)
            if ru.status == 200 and indexavel(ru, comum.analisar_html(ru.texto, ru.final)):
                suspeitas.append(u)
    for u in amostra:
        ru, f = paginas.get(u, (None, None))
        if ru is None or not f:
            continue
        if f.get("title") and comum.PLACEHOLDER.search(f["title"]) and indexavel(ru, f) and u not in suspeitas:
            suspeitas.append(u)
    R.add("PLACEHOLDER", "tecnico", "importante", not suspeitas,
          "Nenhuma página de teste/placeholder indexável (slug ou título com teste, a-confirmar, lorem)",
          ", ".join(suspeitas[:5]) or "nenhuma achada", suspeitas,
          "Remover a página (404/410) ou pôr noindex e tirá-la do sitemap e dos links.", "baixo")

    # Cache-Control em estático com hash no nome
    hashed = []
    for m in re.findall(r'(?:src|href)=["\']([^"\']+\.(?:js|css|woff2?))(?:\?[^"\']*)?["\']', r.texto, re.I):
        if re.search(r"[.\-_][0-9a-f]{8,}\.|/_next/static/|/assets/[^/]+-[A-Za-z0-9_-]{8}\.", m):
            if comum.juntar(final, m):
                hashed.append(comum.juntar(final, m))
    hashed = list(dict.fromkeys(hashed))[:4]
    if hashed:
        sem, curto = [], []
        for u in hashed:
            ru = comum.cabeca(u)
            cc = ru.h("cache-control")
            if ru.status == 200 and not cc:
                sem.append(u)
            elif ru.status == 200 and "immutable" not in cc:
                mx = re.search(r"max-age=(\d+)", cc)
                if not mx or int(mx.group(1)) < 2592000:
                    curto.append(f"{urlparse(u).path} ({cc})")
        R.add("CACHE_ESTATICO", "velocidade", "importante", not sem, "JS/CSS com hash no nome têm Cache-Control",
              ", ".join(urlparse(u).path for u in sem[:3]) or f"{len(hashed)} arquivo(s) conferidos", sem,
              "Enviar 'Cache-Control: public, max-age=31536000, immutable' nos arquivos com hash no nome.", "baixo")
        if curto:
            R.add("CACHE_CURTO", "velocidade", "menor", True, "Cache de estático com hash é curto (ideal 1 ano, immutable)",
                  ", ".join(curto[:3]), correcao="Subir o max-age dos estáticos com hash para 1 ano e acrescentar immutable.",
                  aviso=True)
    else:
        R.add("CACHE_ESTATICO", "velocidade", "importante", True,
              "Estáticos com hash no nome: nenhum achado na home para conferir cache", "", aviso=True)

    # Sitemap enviado ao Search Console (só leitura)
    if sem_gsc:
        R.add("SITEMAP_ENVIADO_GSC", "medicao", "importante", True, "Sitemap enviado ao Search Console: não consultado (--sem-gsc)",
              "", aviso=True)
    else:
        est, txt = sitemap_enviado(oficial)
        R.add("SITEMAP_ENVIADO_GSC", "medicao", "importante", est == "ok", "Sitemap enviado ao Search Console", txt,
              correcao="Enviar o sitemap no Search Console (gsc.py sitemap PROPRIEDADE URL --confirmar, com aval humano).",
              aviso=(est == "aviso"))

    # llms.txt: informativo, fora da nota (sem evidência de que os mecanismos de IA o usem)
    rl = comum.buscar(origem + "/llms.txt")
    R.add("LLMS_TXT", "geo", "info", True, "llms.txt na raiz (informativo, fora da nota)",
          "existe" if rl.status == 200 else f"não existe ({rl.status})", aviso=True)

    # Robôs: o servidor deixa entrar?
    for nome, ua in comum.BOTS.items():
        rb = comum.buscar(origem + "/", ua=ua)
        busca = nome in ("Googlebot", "Bingbot")
        R.add(id_bot(nome), "tecnico" if busca else "geo", "critico", rb.status == 200,
              f"{nome} consegue abrir a home", f"{rb.status or rb.erro} em {rb.final}", [origem + "/"],
              f"Liberar o user-agent {nome} no firewall/CDN/WAF (hoje bloqueado ou com erro). Bot que não entra não cita.", "medio")
    return R


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("--extra", nargs="*", default=[], help="URLs internas (absolutas ou caminhos como /contato/) para checar além das do sitemap")
    ap.add_argument("--json", help="salvar o resultado em arquivo")
    ap.add_argument("--max-sitemap", type=int, default=150, help="quantas URLs do sitemap testar o status (padrão 150)")
    ap.add_argument("--sem-gsc", action="store_true", help="não consultar o Search Console")
    a = ap.parse_args()
    comum.utf8()
    base = comum.normalizar_alvo(a.url)
    print(f"Sonda SEO · {base} · {time.strftime('%Y-%m-%d %H:%M')}\n")
    R = executar(base, a.extra, a.max_sitemap, a.sem_gsc)
    p = R.placar()
    p["texto"] = f"{p['passa']}/{p['total']}"
    R.imprimir_placar()
    if a.json:
        dados = R.json()
        dados["placar"] = p
        comum.salvar_json(a.json, dados)
        print(f"Salvo em {a.json}")


if __name__ == "__main__":
    main()
