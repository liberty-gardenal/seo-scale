#!/usr/bin/env python3
"""Search Console para o SEO Scale (passo 0 obrigatório).

O que faz, na ordem, com `inicio`:
  1. confere a autenticação da conta autorizada;
  2. procura a propriedade do cliente (domínio ou prefixo);
  3. com acesso: puxa 16 meses e 90 dias para medicoes/;
  4. sem propriedade: mostra o que criaria. Com --confirmar, cria a propriedade de domínio e gera o
     registro TXT de verificação. Pôr o TXT no DNS é ação humana: o script nunca mexe em DNS.

Credenciais (nunca impressas), em ordem de prioridade:
  1. token salvo por `auth`, em SEO_TOKEN_FILE (padrão ~/.config/seo-scale/token.json; se não existir e o antigo ~/.config/seo-geo/token.json existir, usa o antigo);
  2. variáveis de ambiente SEO_GOOGLE_CLIENT_ID, SEO_GOOGLE_CLIENT_SECRET, SEO_GOOGLE_REFRESH_TOKEN
     (refresh token já pronto, de qualquer origem).
  Para `auth`: SEO_OAUTH_CLIENT_FILE aponta o client_secret.json de um app OAuth "Desktop"
  (Search Console API e Site Verification API ativas no Google Cloud).

LEITURA (sites, puxar, inicio, sitemap sem URL) funciona com qualquer das duas credenciais.
ESCRITA (criar, verificar, sitemap com URL) exige escopo de escrita (webmasters; criar e verificar
também siteverification) e a flag --confirmar. Sem --confirmar o comando só mostra o que faria e
não escreve nada. Sem escopo de escrita na credencial, falha com mensagem clara.

Comandos:
  auth                                  autoriza uma conta Google (abre o navegador, uma vez)
  inicio DOMINIO [--pasta P] [--marca a,b] [--confirmar]
  puxar PROPRIEDADE --saida PASTA [--marca a,b]
  criar DOMINIO [--prefixo] [--pasta P] [--confirmar]   cria a propriedade e mostra o que pôr no DNS/site
  verificar DOMINIO [--prefixo] [--pasta P] [--confirmar]   depois do TXT no ar: verifica a posse
  sitemap PROPRIEDADE [URL_DO_SITEMAP] [--confirmar]   lista ou envia sitemap
  sites                                 lista as propriedades da conta

Saída (código): 0 com acesso · 2 sem autenticação ou sem escopo · 3 aguardando verificação humana
ou simulação sem --confirmar · 4 propriedade existe mas a conta não tem acesso · 1 erro.
Só Python 3, sem dependências.
"""
import argparse, base64, hashlib, http.server, json, os, secrets, sys, time
import urllib.parse, urllib.request, urllib.error, webbrowser
from datetime import date, timedelta

ESC_WM = "https://www.googleapis.com/auth/webmasters"
ESC_SV = "https://www.googleapis.com/auth/siteverification"
SCOPES = [ESC_WM, ESC_SV]
TOKEN_PADRAO = os.path.join(os.path.expanduser("~"), ".config", "seo-scale", "token.json")
TOKEN_ANTIGO = os.path.join(os.path.expanduser("~"), ".config", "seo-geo", "token.json")
WM = "https://www.googleapis.com/webmasters/v3"
SV = "https://www.googleapis.com/siteVerification/v1"
PORTA = 5859
COM_ACESSO = ("siteOwner", "siteFullUser", "siteRestrictedUser")


class Erro(Exception):
    def __init__(self, msg, codigo=1, http=None):
        super().__init__(msg); self.codigo = codigo; self.http = http


# ---------- credenciais ----------

def caminho_token():
    """SEO_TOKEN_FILE tem prioridade; senão o padrão novo; se só o antigo (seo-geo) existir, usa o antigo."""
    if os.environ.get("SEO_TOKEN_FILE"):
        return os.environ["SEO_TOKEN_FILE"]
    if not os.path.exists(TOKEN_PADRAO) and os.path.exists(TOKEN_ANTIGO):
        return TOKEN_ANTIGO
    return TOKEN_PADRAO

def ler_client():
    p = os.environ.get("SEO_OAUTH_CLIENT_FILE")
    if not p or not os.path.exists(p):
        raise Erro("Client OAuth não encontrado. Para `auth` (escritas), aponte SEO_OAUTH_CLIENT_FILE para o client_secret.json "
                   "de um app OAuth 'Desktop' (Search Console API e Site Verification API ativas no Google Cloud). "
                   "Alternativa: defina SEO_GOOGLE_CLIENT_ID, SEO_GOOGLE_CLIENT_SECRET e SEO_GOOGLE_REFRESH_TOKEN.", 2)
    raw = json.load(open(p, encoding="utf-8"))
    c = raw.get("installed") or raw.get("web") or {}
    return c["client_id"], c["client_secret"]

def ler_token():
    """Token gravado por `auth`, se existir; senão None."""
    p = caminho_token()
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8")), p
    return None, p

def credencial_env():
    """Refresh token pronto, vindo do ambiente (SEO_GOOGLE_*)."""
    c = tuple(os.environ.get(k) for k in
              ("SEO_GOOGLE_CLIENT_ID", "SEO_GOOGLE_CLIENT_SECRET", "SEO_GOOGLE_REFRESH_TOKEN"))
    return c if all(c) else None

def gravar_token(tok):
    p = caminho_token()
    os.makedirs(os.path.dirname(p), exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(tok, f)
    try:
        os.chmod(p, 0o600)
    except OSError:
        pass

def post_form(url, dados):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(dados).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))
    except urllib.error.HTTPError as e:
        corpo = e.read().decode("utf-8", "replace")
        if "invalid_grant" in corpo:
            raise Erro("SEM_AUTH: a autorização expirou ou foi revogada. Rode: python3 gsc.py auth "
                       "(com o app OAuth em modo 'teste' no Google Cloud, a autorização vence em 7 dias; "
                       "publique o app em 'produção' para não vencer).", 2)
        raise Erro(f"Falha no OAuth ({e.code}).", 1)

_cache = {}

def _renovar(cid, csec, refresh):
    return post_form("https://oauth2.googleapis.com/token", {
        "client_id": cid, "client_secret": csec, "refresh_token": refresh, "grant_type": "refresh_token"})

def _escopos(texto):
    return set((texto or "").split())

def _do_arquivo():
    """(access_token, expira, escopo, origem) a partir do token salvo por `auth`, ou None."""
    tok, _ = ler_token()
    if not (tok and tok.get("refresh_token")):
        return None
    exp = tok.get("expiry") or (tok.get("expiry_date", 0) / 1000)
    if not (tok.get("access_token") and exp > time.time() + 60):
        cid = tok.get("client_id"); csec = tok.get("client_secret")
        if not (cid and csec):
            cid, csec = ler_client()
        novo = _renovar(cid, csec, tok["refresh_token"])
        tok["access_token"] = novo["access_token"]
        tok["expiry"] = time.time() + int(novo.get("expires_in", 3600))
        tok.pop("expiry_date", None)
        if novo.get("scope"):
            tok["scope"] = novo["scope"]
        gravar_token(tok)
    return (tok["access_token"], tok["expiry"], tok.get("scope", ""), "token do auth")

def _do_env():
    m = credencial_env()
    if not m:
        return None
    novo = _renovar(*m)
    return (novo["access_token"], time.time() + int(novo.get("expires_in", 3600)), novo.get("scope", ""), "token do ambiente (SEO_GOOGLE_*)")

def access_token(necessarios=None):
    """Access token. Leitura (necessarios vazio): qualquer credencial. Escrita: a primeira credencial
    cujo escopo contém todos os escopos de `necessarios` (conjunto de URLs de escopo)."""
    necessarios = set(necessarios or ())
    chave = "|".join(sorted(necessarios)) or "leitura"
    c = _cache.get(chave)
    if c and c["exp"] > time.time() + 60:
        return c["at"]
    achado = None; vistos = []
    for fonte in (_do_arquivo, _do_env):
        r = fonte()
        if not r:
            continue
        vistos.append(r)
        if necessarios <= _escopos(r[2]):
            achado = r
            break
    if achado is None:
        if necessarios:
            falta = ", ".join(sorted(e.rsplit("/", 1)[-1] for e in necessarios))
            if vistos:
                raise Erro(f"SEM_ESCOPO_ESCRITA: a credencial atual não tem o escopo de escrita necessário ({falta}); "
                           "tokens só de leitura (webmasters.readonly) não servem. Rode: python3 gsc.py auth "
                           "(com SEO_OAUTH_CLIENT_FILE) ou faça pela interface do Search Console.", 2)
            raise Erro(f"SEM_AUTH: esta ação escreve no Search Console e precisa de credencial com escopo {falta}. "
                       "Rode: python3 gsc.py auth (com SEO_OAUTH_CLIENT_FILE) ou faça pela interface.", 2)
        raise Erro("SEM_AUTH: nenhuma credencial. Defina SEO_GOOGLE_CLIENT_ID, SEO_GOOGLE_CLIENT_SECRET e "
                   "SEO_GOOGLE_REFRESH_TOKEN, ou rode python3 gsc.py auth.", 2)
    _cache[chave] = {"at": achado[0], "exp": achado[1], "escopo": achado[2], "origem": achado[3]}
    return achado[0]

def origem_leitura():
    access_token()
    return _cache["leitura"]["origem"]


# ---------- HTTP ----------

def api(metodo, url, corpo=None, escopos=None):
    dados = json.dumps(corpo).encode() if corpo is not None else None
    req = urllib.request.Request(url, data=dados, method=metodo, headers={
        "Authorization": "Bearer " + access_token(escopos), "Content-Type": "application/json"})
    try:
        r = urllib.request.urlopen(req, timeout=60)
        txt = r.read().decode("utf-8", "replace")
        return json.loads(txt) if txt.strip() else {}
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", "replace")
        try:
            msg = json.loads(txt).get("error", {}).get("message", txt[:300])
        except ValueError:
            msg = txt[:300]
        if "has not been used" in msg or "is disabled" in msg or "accessNotConfigured" in txt:
            msg += " → ative a API no Google Cloud do client OAuth usado."
        raise Erro(f"{metodo} {url.split('?')[0]} → {e.code}: {msg}", 1, e.code)

def q(s):
    return urllib.parse.quote(s, safe="")


# ---------- domínio e propriedade ----------

def limpar_dominio(d):
    d = d.strip().lower()
    for pre in ("sc-domain:", "https://", "http://"):
        if d.startswith(pre):
            d = d[len(pre):]
    d = d.split("/")[0]
    return d[4:] if d.startswith("www.") else d

def candidatas(dom):
    return [f"sc-domain:{dom}", f"https://{dom}/", f"https://www.{dom}/", f"http://{dom}/", f"http://www.{dom}/"]

def listar_sites():
    return api("GET", f"{WM}/sites").get("siteEntry", [])

def achar(dom, sites):
    por_url = {s["siteUrl"]: s["permissionLevel"] for s in sites}
    achadas = [(u, por_url[u]) for u in candidatas(dom) if u in por_url]
    com = [x for x in achadas if x[1] in COM_ACESSO]
    return (com or achadas or [None])[0], achadas


# ---------- dados ----------

def consulta(prop, ini, fim, dims=None, limite=1000, filtros=None):
    corpo = {"startDate": ini, "endDate": fim, "rowLimit": limite, "dataState": "final"}
    if dims:
        corpo["dimensions"] = dims
    if filtros:
        corpo["dimensionFilterGroups"] = [{"filters": filtros}]
    return api("POST", f"{WM}/sites/{q(prop)}/searchAnalytics/query", corpo).get("rows", [])

def termos_marca(dom, marca):
    if marca:
        return [m.strip().lower().replace(" ", "") for m in marca.split(",") if m.strip()]
    return [dom.split(".")[0].replace("-", "")]

def eh_marca(texto, termos):
    t = texto.lower().replace(" ", "").replace("-", "")
    return any(m in t for m in termos)

def br(x, casas=0):
    s = f"{x:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")

def puxar(prop, saida, marca=None):
    os.makedirs(saida, exist_ok=True)
    fim = date.today() - timedelta(days=3)
    f = fim.isoformat()
    i90 = (fim - timedelta(days=89)).isoformat()
    i16 = (fim - timedelta(days=486)).isoformat()
    dom = limpar_dominio(prop)
    termos = termos_marca(dom, marca)

    dias = consulta(prop, i16, f, ["date"], 25000)
    meses = {}
    for r in dias:
        m = r["keys"][0][:7]
        a = meses.setdefault(m, {"cliques": 0, "impressoes": 0, "_pos": 0.0})
        a["cliques"] += r["clicks"]; a["impressoes"] += r["impressions"]; a["_pos"] += r["position"] * r["impressions"]
    for a in meses.values():
        a["posicao"] = round(a.pop("_pos") / a["impressoes"], 1) if a["impressoes"] else None
        a["ctr"] = round(a["cliques"] / a["impressoes"], 4) if a["impressoes"] else 0

    tot90 = (consulta(prop, i90, f) or [{"clicks": 0, "impressions": 0, "ctr": 0, "position": 0}])[0]
    consultas = consulta(prop, i90, f, ["query"], 5000)
    paginas = consulta(prop, i90, f, ["page"], 5000)
    aparencia = consulta(prop, i90, f, ["searchAppearance"], 100)
    dispositivo = consulta(prop, i90, f, ["device"], 10)
    # insumos para oportunidades.py: consulta x página, janelas de 28 dias e países
    consulta_pagina = consulta(prop, i90, f, ["query", "page"], 25000)
    f28 = f
    i28 = (fim - timedelta(days=27)).isoformat()
    f28a = (fim - timedelta(days=28)).isoformat()
    i28a = (fim - timedelta(days=55)).isoformat()
    paginas_28 = consulta(prop, i28, f28, ["page"], 5000)
    paginas_28a = consulta(prop, i28a, f28a, ["page"], 5000)
    consultas_28 = consulta(prop, i28, f28, ["query"], 5000)
    consultas_28a = consulta(prop, i28a, f28a, ["query"], 5000)
    paises = consulta(prop, i90, f, ["country"], 20)

    marca_c = sum(r["clicks"] for r in consultas if eh_marca(r["keys"][0], termos))
    total_c_q = sum(r["clicks"] for r in consultas) or 0
    ataque = sorted([r for r in consultas if 8 <= r["position"] <= 20 and not eh_marca(r["keys"][0], termos)],
                    key=lambda r: -r["impressions"])[:30]
    zero = sorted([r for r in paginas if r["clicks"] == 0], key=lambda r: -r["impressions"])[:20]
    ctr_baixa = sorted([r for r in paginas if r["position"] <= 10 and r["impressions"] >= 100 and r["ctr"] < 0.01],
                       key=lambda r: -r["impressions"])[:20]

    hoje = date.today().isoformat()
    bruto = {"propriedade": prop, "puxado_em": hoje, "periodo_90d": [i90, f], "periodo_16m": [i16, f],
             "marca_termos": termos, "total_90d": tot90, "meses": meses, "consultas_90d": consultas,
             "paginas_90d": paginas, "aparencia_90d": aparencia, "dispositivo_90d": dispositivo,
             "consulta_pagina_90d": consulta_pagina, "periodo_28d": [i28, f28], "periodo_28d_anterior": [i28a, f28a],
             "paginas_28d": paginas_28, "paginas_28d_anterior": paginas_28a,
             "consultas_28d": consultas_28, "consultas_28d_anterior": consultas_28a, "pais_90d": paises}
    arq = os.path.join(saida, f"gsc-{hoje}.json")
    json.dump(bruto, open(arq, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    L = [f"# Search Console · {prop}", "",
         f"Puxado em {hoje} pela API (dados finais, até {f}). Bruto: `{os.path.basename(arq)}`.", "",
         "## Últimos 90 dias", "",
         f"- Cliques: {br(tot90['clicks'])} · Impressões: {br(tot90['impressions'])} · "
         f"CTR: {br(tot90['ctr'] * 100, 2)}% · Posição média: {br(tot90['position'], 1)}",
         f"- Cliques de marca ({', '.join(termos)}): {br(marca_c)} de {br(total_c_q)} nas consultas listadas"
         + (f" ({br(marca_c / total_c_q * 100, 0)}%)" if total_c_q else ""),
         "", "## 16 meses, por mês", "", "| Mês | Cliques | Impressões | CTR | Posição |", "|---|---|---|---|---|"]
    for m in sorted(meses):
        a = meses[m]
        L.append(f"| {m} | {br(a['cliques'])} | {br(a['impressoes'])} | {br(a['ctr'] * 100, 2)}% | {br(a['posicao'], 1) if a['posicao'] else '—'} |")
    L += ["", "## Zona de ataque: buscas sem marca nas posições 8 a 20", "",
          "| Busca | Impressões | Cliques | Posição |", "|---|---|---|---|"]
    L += [f"| {r['keys'][0]} | {br(r['impressions'])} | {br(r['clicks'])} | {br(r['position'], 1)} |" for r in ataque] or ["| (nenhuma) | | | |"]
    L += ["", "## Página 1 com CTR abaixo de 1% (problema de título)", "", "| Página | Impressões | CTR | Posição |", "|---|---|---|---|"]
    L += [f"| {r['keys'][0]} | {br(r['impressions'])} | {br(r['ctr'] * 100, 2)}% | {br(r['position'], 1)} |" for r in ctr_baixa] or ["| (nenhuma) | | | |"]
    L += ["", "## Páginas com impressão e zero clique", "", "| Página | Impressões | Posição |", "|---|---|---|"]
    L += [f"| {r['keys'][0]} | {br(r['impressions'])} | {br(r['position'], 1)} |" for r in zero] or ["| (nenhuma) | | |"]
    L += ["", "## Tipos de aparição na busca (90 dias)", "",
          "Confira aqui e no relatório de desempenho da interface se há linha das respostas de IA do Google; "
          "registre o que aparecer na linha de base de GEO (M3).", "",
          "| Aparição | Cliques | Impressões |", "|---|---|---|"]
    L += [f"| {r['keys'][0]} | {br(r['clicks'])} | {br(r['impressions'])} |" for r in aparencia] or ["| (nenhuma pela API) | | |"]
    L += ["", "| Dispositivo | Cliques | Impressões | Posição |", "|---|---|---|---|"]
    L += [f"| {r['keys'][0]} | {br(r['clicks'])} | {br(r['impressions'])} | {br(r['position'], 1)} |" for r in dispositivo]
    L += ["", f"Próximo passo: `python3 scripts/oportunidades.py --gsc {os.path.basename(arq)}` cruza estes dados em oportunidades."]
    if not dias:
        L += ["", "> Sem dados no período: propriedade nova ou recém-verificada. Os números começam a aparecer em alguns dias; não conclua nada antes disso."]
    md = os.path.join(saida, "gsc-resumo.md")
    open(md, "w", encoding="utf-8").write("\n".join(L) + "\n")
    return arq, md, tot90


# ---------- criação e verificação ----------

def site_verificacao(dom, prefixo):
    if prefixo:
        return {"type": "SITE", "identifier": f"https://{dom}/"}, "META"
    return {"type": "INET_DOMAIN", "identifier": dom}, "DNS_TXT"

def criar(dom, prefixo=False, pasta=None, confirmar=False):
    site, metodo = site_verificacao(dom, prefixo)
    prop = f"https://{dom}/" if prefixo else f"sc-domain:{dom}"
    if not confirmar:
        print(f"[SIMULAÇÃO] com --confirmar: pediria o token de verificação ({metodo}) de {dom} e criaria a propriedade {prop} "
              "na conta autorizada. Nada foi escrito.")
        return None
    esc = {ESC_WM, ESC_SV}
    tok = api("POST", f"{SV}/token", {"site": site, "verificationMethod": metodo}, escopos=esc)["token"]
    api("PUT", f"{WM}/sites/{q(prop)}", escopos=esc)
    pend = {"dominio": dom, "propriedade": prop, "metodo": metodo, "valor": tok, "criado_em": date.today().isoformat()}
    if metodo == "DNS_TXT":
        instr = (f"Registro TXT no DNS de {dom} (nome '@' ou vazio, valor abaixo). Quem tem o DNS do cliente faz; "
                 f"a propagação leva de minutos a algumas horas.\n  TXT  @  {tok}")
    else:
        instr = f"Meta tag no <head> da home https://{dom}/ (exige publicar no site, portão de publicação):\n  {tok}"
    pend["instrucao"] = instr
    if pasta:
        os.makedirs(os.path.join(pasta, "medicoes"), exist_ok=True)
        json.dump(pend, open(os.path.join(pasta, "medicoes", "gsc-verificacao.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)
    return pend

def verificar(dom, prefixo=False, confirmar=False):
    site, metodo = site_verificacao(dom, prefixo)
    prop = f"https://{dom}/" if prefixo else f"sc-domain:{dom}"
    if not confirmar:
        print(f"[SIMULAÇÃO] com --confirmar: pediria ao Google que verificasse a posse de {dom} ({metodo}) e adicionaria "
              f"{prop} à conta autorizada. Nada foi escrito.")
        return None
    esc = {ESC_WM, ESC_SV}
    api("POST", f"{SV}/webResource?verificationMethod={metodo}", {"site": site}, escopos=esc)
    api("PUT", f"{WM}/sites/{q(prop)}", escopos=esc)
    return prop


# ---------- auth (loopback, uma vez) ----------

def cmd_auth(a):
    cid, csec = ler_client()
    redirect = f"http://localhost:{PORTA}/callback"
    verif = base64.urlsafe_b64encode(secrets.token_bytes(32)).rstrip(b"=").decode()
    desafio = base64.urlsafe_b64encode(hashlib.sha256(verif.encode()).digest()).rstrip(b"=").decode()
    estado = secrets.token_urlsafe(16)
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": cid, "redirect_uri": redirect, "response_type": "code", "scope": " ".join(SCOPES),
        "access_type": "offline", "prompt": "consent", "state": estado,
        "code_challenge": desafio, "code_challenge_method": "S256"})
    resultado = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if not self.path.startswith("/callback"):
                self.send_response(404); self.end_headers(); return
            resultado["code"] = (qs.get("code") or [None])[0]
            resultado["erro"] = (qs.get("error") or [None])[0]
            resultado["state"] = (qs.get("state") or [None])[0]
            self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
            self.wfile.write("<h2 style='font-family:sans-serif'>Pronto. Pode fechar esta aba e voltar ao terminal.</h2>".encode())
        def log_message(self, *x):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", PORTA), H)
    print("Entre com a conta Google que é dona/usuária das propriedades.")
    print("Se o navegador não abrir, cole esta URL:\n" + url + "\n")
    webbrowser.open(url)
    while "code" not in resultado:
        srv.handle_request()
    srv.server_close()
    if resultado.get("erro") or resultado.get("state") != estado or not resultado.get("code"):
        raise Erro(f"Autorização não concluída ({resultado.get('erro') or 'state inválido'}).", 2)
    tok = post_form("https://oauth2.googleapis.com/token", {
        "client_id": cid, "client_secret": csec, "code": resultado["code"], "code_verifier": verif,
        "redirect_uri": redirect, "grant_type": "authorization_code"})
    tok["expiry"] = time.time() + int(tok.pop("expires_in", 3600))
    tok["client_id"], tok["client_secret"] = cid, csec
    gravar_token(tok)
    print(f"Autorizado. Token salvo em {caminho_token()} (fora do SEO Scale). Agora: python3 gsc.py sites")


# ---------- comandos ----------

def cmd_sites(a):
    for s in sorted(listar_sites(), key=lambda s: s["siteUrl"]):
        print(f"{s['permissionLevel']:20} {s['siteUrl']}")

def _mostrar_pend(pend, dom, pasta):
    print("  " + pend["instrucao"])
    print(f"  Depois do TXT no ar: python3 gsc.py verificar {dom} --confirmar" + (f" --pasta {pasta}" if pasta else ""))

def cmd_inicio(a):
    dom = limpar_dominio(a.dominio)
    medicoes = os.path.join(a.pasta, "medicoes") if a.pasta else "."
    print(f"Search Console · {dom}")
    print(f"  (leitura via {origem_leitura()})")
    melhor, achadas = achar(dom, listar_sites())
    if melhor and melhor[1] in COM_ACESSO:
        prop = melhor[0]
        dup = [u for u, _ in achadas if u != prop]
        print(f"ACESSO {prop} ({melhor[1]})" + (f"; também existe: {', '.join(dup)} (higiene: padronizar na de domínio)" if dup else ""))
        arq, md, t = puxar(prop, medicoes, a.marca)
        print(f"  90 dias: {br(t['clicks'])} cliques, {br(t['impressions'])} impressões, posição {br(t['position'], 1)}")
        print(f"  Salvo: {arq} e {md}")
        if not prop.startswith("sc-domain:"):
            print("  Aviso: só há propriedade de prefixo. Recomendado criar a de domínio (gsc.py criar) para ver todos os hosts.")
        return 0
    if melhor and melhor[1] == "siteUnverifiedUser":
        print(f"AGUARDANDO_VERIFICACAO {melhor[0]}: a propriedade está na conta, mas a posse não foi verificada.")
        try:
            pend = criar(dom, melhor[0].startswith("http"), a.pasta, a.confirmar)
        except Erro as e:
            print(f"  Não consegui gerar o token de verificação: {e}")
            return 2
        if pend:
            _mostrar_pend(pend, dom, a.pasta)
        return 3
    if melhor:
        print(f"SEM_PERMISSAO {melhor[0]} ({melhor[1]}): peça ao dono da propriedade acesso 'Proprietário' ou 'Completo' "
              f"para a conta autorizada, ou verifique a posse por DNS (gsc.py criar {dom} --confirmar).")
        return 4
    print(f"AUSENTE: nenhuma propriedade de {dom} na conta autorizada.")
    try:
        pend = criar(dom, False, a.pasta, a.confirmar)
    except Erro as e:
        print(f"  Não consegui criar a propriedade: {e}")
        return 2
    if not pend:
        return 3
    print(f"CRIADA {pend['propriedade']} (não verificada).")
    print("  Se o cliente já tinha Search Console em outra conta, a verificação dá acesso ao histórico dele; "
          "se nunca teve, os dados começam a contar a partir de agora.")
    _mostrar_pend(pend, dom, a.pasta)
    return 3

def cmd_puxar(a):
    arq, md, t = puxar(a.propriedade, a.saida, a.marca)
    print(f"Salvo: {arq} e {md}")

def cmd_criar(a):
    dom = limpar_dominio(a.dominio)
    pend = criar(dom, a.prefixo, a.pasta, a.confirmar)
    if not pend:
        return 3
    print(f"CRIADA {pend['propriedade']} (não verificada).")
    _mostrar_pend(pend, dom, a.pasta)
    return 3

def cmd_verificar(a):
    dom = limpar_dominio(a.dominio)
    try:
        prop = verificar(dom, a.prefixo, a.confirmar)
    except Erro as e:
        if e.http in (400, 403):
            print(f"AINDA_NAO: o Google não encontrou o registro ({e}). Confira o TXT com 'nslookup -type=TXT {dom}' e tente de novo mais tarde.")
            return 3
        raise
    if not prop:
        return 3
    print(f"VERIFICADA {prop}: a conta autorizada é proprietária.")
    if a.pasta:
        arq, md, _ = puxar(prop, os.path.join(a.pasta, "medicoes"))
        print(f"  Dados puxados: {md}")
    print(f"  Próximo: enviar o sitemap (gsc.py sitemap {prop} https://{dom}/sitemap.xml --confirmar) quando ele estiver no ar.")
    return 0

def cmd_sitemap(a):
    if a.url:
        if a.confirmar:
            api("PUT", f"{WM}/sites/{q(a.propriedade)}/sitemaps/{q(a.url)}", escopos={ESC_WM})
            print(f"Sitemap enviado: {a.url}")
        else:
            print(f"[SIMULAÇÃO] com --confirmar: enviaria o sitemap {a.url} para {a.propriedade}. Nada foi escrito.")
    for s in api("GET", f"{WM}/sites/{q(a.propriedade)}/sitemaps").get("sitemap", []):
        urls = ",".join(str(c.get("submitted")) for c in s.get("contents", []))
        print(f"{s['path']} · enviado {s.get('lastSubmitted', '-')} · erros {s.get('errors', 0)} · avisos {s.get('warnings', 0)} · URLs {urls or '-'}")


def main():
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Search Console (passo 0 do SEO Scale). Leituras usam SEO_GOOGLE_* ou o token do `auth`; escritas exigem escopo de escrita e --confirmar.")
    sp = ap.add_subparsers(dest="cmd", required=True)
    sp.add_parser("auth"); sp.add_parser("sites")
    p = sp.add_parser("inicio"); p.add_argument("dominio"); p.add_argument("--pasta"); p.add_argument("--marca"); p.add_argument("--confirmar", action="store_true")
    p = sp.add_parser("puxar"); p.add_argument("propriedade"); p.add_argument("--saida", required=True); p.add_argument("--marca")
    p = sp.add_parser("criar"); p.add_argument("dominio"); p.add_argument("--prefixo", action="store_true"); p.add_argument("--pasta"); p.add_argument("--confirmar", action="store_true")
    p = sp.add_parser("verificar"); p.add_argument("dominio"); p.add_argument("--prefixo", action="store_true"); p.add_argument("--pasta"); p.add_argument("--confirmar", action="store_true")
    p = sp.add_parser("sitemap"); p.add_argument("propriedade"); p.add_argument("url", nargs="?"); p.add_argument("--confirmar", action="store_true")
    a = ap.parse_args()
    fn = {"auth": cmd_auth, "sites": cmd_sites, "inicio": cmd_inicio, "puxar": cmd_puxar, "criar": cmd_criar,
          "verificar": cmd_verificar, "sitemap": cmd_sitemap}[a.cmd]
    try:
        sys.exit(fn(a) or 0)
    except Erro as e:
        print(str(e), file=sys.stderr)
        sys.exit(e.codigo)


if __name__ == "__main__":
    main()
