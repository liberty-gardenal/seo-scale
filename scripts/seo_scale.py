#!/usr/bin/env python3
"""SEO Scale: comando principal. Orquestra as ferramentas, consolida nota e backlog, compara medições.

Uso:
  seo_scale.py auditar URL --pasta PROJETO/seo [--max-paginas 200] [--rapido] [--sem-psi] [--sem-gsc]
                           [--marca a,b] [--so sonda,rastreio,schema,velocidade,gsc]
  seo_scale.py comparar ANTES.json DEPOIS.json [--md SAIDA.md]
  seo_scale.py relatorio PASTA [--medicao AAAA-MM-DD]
  seo_scale.py checar

`auditar` cria PASTA/medicoes/AAAA-MM-DD/ (nunca sobrescreve: se existir, usa -2, -3), roda cada
ferramenta por subprocesso (log em logs/<ferramenta>.log), e escreve 00-auditoria.md, backlog.csv e
medicoes/<data>/auditoria.json. Ferramenta ausente ou que falhou vira "não rodou: motivo" e a auditoria segue.
O Search Console só é lido (gsc.py inicio sem --confirmar). Só Python 3.9+, sem dependências.
"""
import argparse
import csv
import json
import math
import os
import re
import subprocess
import sys
import threading
from urllib.parse import urlparse

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import comum  # noqa: E402

ROTULO = {"tecnico": "Técnico", "conteudo": "Conteúdo", "velocidade": "Velocidade", "geo": "GEO",
          "autoridade": "Autoridade", "medicao": "Medição"}
PESO_ESFORCO = {"baixo": 1, "medio": 2, "alto": 3}
ARQ_FERRAMENTA = {"sonda": "sonda.json", "rastreio": "rastreio.json", "schema": "schema.json",
                  "velocidade": "velocidade.json", "oportunidades": "oportunidades.json"}
ORDEM_FERRAMENTAS = ["sonda", "rastreio", "schema", "velocidade", "oportunidades"]
NAO_PROMETER = [
    "Posição no Google não se promete: depende de concorrência, intenção de busca e algoritmo.",
    "Data de indexação não se promete: o Google decide quando rastrear e indexar (pedir indexação não garante).",
    "Resposta de IA (ChatGPT, Gemini, Perplexity) não se promete: é probabilística; mede-se por amostras repetidas (lei 8).",
    "O que se entrega é o que está sob controle do site: correções, conteúdo, medição. Resultado se acompanha, não se garante.",
]


# ---------------------------------------------------------------- utilitários

def ler_json(caminho):
    try:
        with open(caminho, encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return None


def achados_de(d):
    return d.get("achados", []) if isinstance(d, dict) else []


def criar_medicao(pasta, data=None):
    """Cria medicoes/AAAA-MM-DD (ou -2, -3...) sem nunca reaproveitar uma pasta existente."""
    data = data or comum.hoje()
    base = os.path.join(pasta, "medicoes")
    os.makedirs(base, exist_ok=True)
    n = 1
    while True:
        nome = data if n == 1 else f"{data}-{n}"
        caminho = os.path.join(base, nome)
        try:
            os.mkdir(caminho)
            return caminho
        except FileExistsError:
            n += 1


def medicao_mais_recente(pasta):
    base = os.path.join(pasta, "medicoes")
    pastas = []
    if os.path.isdir(base):
        for nome in os.listdir(base):
            m = re.match(r"^(\d{4}-\d{2}-\d{2})(?:-(\d+))?$", nome)
            if m and os.path.isdir(os.path.join(base, nome)):
                pastas.append(((m.group(1), int(m.group(2) or 1)), nome))
    return sorted(pastas)[-1][1] if pastas else None


def rodar_proc(cmd, log, timeout):
    """Roda o subprocesso, grava a saída no log. -> (código, motivo_de_falha_ou_vazio)."""
    os.makedirs(os.path.dirname(log), exist_ok=True)
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                           env=dict(os.environ, PYTHONIOENCODING="utf-8"))
        saida = p.stdout.decode("utf-8", "replace")
        with open(log, "w", encoding="utf-8") as fh:
            fh.write("$ " + " ".join(cmd) + "\n\n" + saida)
        return p.returncode, ""
    except subprocess.TimeoutExpired as e:
        saida = (e.stdout or b"").decode("utf-8", "replace") if isinstance(e.stdout, bytes) else ""
        with open(log, "w", encoding="utf-8") as fh:
            fh.write("$ " + " ".join(cmd) + "\n\n" + saida + f"\n[tempo esgotado: {timeout}s]\n")
        return -1, f"tempo esgotado ({timeout}s)"
    except Exception as e:
        return -1, f"erro ao iniciar: {type(e).__name__}: {e}"[:200]


def script(nome):
    return os.path.join(AQUI, nome + ".py")


# ---------------------------------------------------------------- consolidação

def consolidar(jsons, nao_rodou, alvo, data=None, arquivos=None):
    """Junta os achados das ferramentas num único relatório no contrato (ferramenta 'seo_scale')."""
    todos = []
    for ferr in sorted(jsons, key=lambda f: ORDEM_FERRAMENTAS.index(f) if f in ORDEM_FERRAMENTAS else 99):
        for a in achados_de(jsons[ferr]):
            b = dict(a)
            b["ferramenta"] = ferr
            todos.append(b)
    unico = deduplicar(todos)
    por_pilar = {}
    for p in comum.PILARES:
        ach = [a for a in unico if a.get("pilar") == p]
        pl = comum.placar(ach)
        pl["criticos_abertos"] = sum(1 for a in ach if a["estado"] == "falha" and a["gravidade"] == "critico")
        por_pilar[p] = pl
    return {"ferramenta": "seo_scale", "versao": comum.VERSAO, "alvo": alvo, "data": data or comum.agora(),
            "placar": comum.placar(unico), "achados": unico,
            "dados": {"por_pilar": por_pilar, "ferramentas": sorted(jsons), "nao_rodou": nao_rodou,
                      "arquivos": arquivos or {}, "bruto": len(todos)}}


def deduplicar(achados):
    """Mesmo id + mesmas URLs vindo de duas ferramentas = um achado só (fica o de maior gravidade)."""
    melhor, ordem = {}, []
    for a in achados:
        k = (a.get("id"), tuple(sorted(a.get("urls") or [])))
        if k not in melhor:
            melhor[k] = a
            ordem.append(k)
            continue
        atual = melhor[k]
        pa, pb = comum.GRAVIDADES.get(a["gravidade"], 0), comum.GRAVIDADES.get(atual["gravidade"], 0)
        if pa > pb or (pa == pb and a["estado"] == "falha" and atual["estado"] != "falha"):
            melhor[k] = a
    return [melhor[k] for k in ordem]


def prioridade(a):
    peso = comum.GRAVIDADES.get(a.get("gravidade"), 0)
    alcance = 1 + math.log10(1 + len(a.get("urls") or []))
    return round(peso * alcance / PESO_ESFORCO.get(a.get("esforco", "baixo"), 1), 1)


def backlog(achados):
    """Falhas (sem aviso/info). Críticos sempre primeiro (lei 1: a base técnica quebrada vem antes);
    dentro de cada gravidade, prioridade decrescente."""
    itens = [a for a in achados if a["estado"] == "falha" and comum.GRAVIDADES.get(a["gravidade"], 0) > 0]
    return sorted(itens, key=lambda a: (a["gravidade"] != "critico", -prioridade(a), -comum.GRAVIDADES[a["gravidade"]], a["id"]))


def escrever_backlog(caminho, achados):
    with open(caminho, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "pilar", "gravidade", "titulo", "urls_afetadas", "esforco", "prioridade", "correcao", "ferramenta"])
        for a in backlog(achados):
            w.writerow([a["id"], a["pilar"], a["gravidade"], a["titulo"], len(a.get("urls") or []),
                        a.get("esforco", "baixo"), prioridade(a), a.get("correcao", ""), a.get("ferramenta", "")])


# ---------------------------------------------------------------- relatório em markdown

def _urls(urls, n=10):
    if not urls:
        return ""
    t = ", ".join(f"`{u}`" for u in urls[:n])
    return t + (f" e mais {len(urls) - n}" if len(urls) > n else "")


ACENTO = {"critico": "crítico", "medio": "médio"}


def _ac(t):
    return ACENTO.get(t, t)


def _curto(t, n=140):
    t = " ".join(str(t or "").split())
    return t if len(t) <= n else t[:n - 1].rstrip() + "…"


def _fonte(a, arquivos):
    f = a.get("ferramenta", "?")
    arq = arquivos.get(f)
    return f"{f}" + (f" · `{arq}`" if arq else "")


def escrever_md(caminho, cons):
    d, arq = cons["dados"], cons["dados"].get("arquivos", {})
    nota = cons["placar"]["nota"]
    L = ["# Auditoria SEO + GEO", "",
         f"- Site: {cons['alvo']}", f"- Data: {cons['data']}",
         "- Ferramentas que rodaram: " + (", ".join(f"{f} (`{arq.get(f, '?')}`)" for f in d["ferramentas"]) or "nenhuma")]
    for f, motivo in sorted(d["nao_rodou"].items()):
        L.append(f"- {f}: não rodou: {motivo}")
    L += ["", f"## Nota geral: {nota if nota is not None else 'sem dados'}/100",
          f"{cons['placar']['passa']} de {cons['placar']['total']} checagens passaram, ponderadas por gravidade "
          "(crítico 5, importante 3, menor 1; avisos e info ficam fora). Fonte: soma dos achados de todas as ferramentas acima.", "",
          "| Pilar | Nota | Passa/total | Críticos abertos |", "|---|---|---|---|"]
    for p in comum.PILARES:
        pl = d["por_pilar"].get(p, {"passa": 0, "total": 0, "nota": None, "criticos_abertos": 0})
        L.append(f"| {ROTULO[p]} | {pl['nota'] if pl['nota'] is not None else '-'} | {pl['passa']}/{pl['total']} | {pl['criticos_abertos']} |")
    bl = backlog(cons["achados"])
    L += ["", "## O que corrigir primeiro", ""]
    if bl:
        L += ["Críticos primeiro; depois, prioridade = gravidade × alcance (nº de URLs) ÷ esforço. "
              "Cada item mostra a regra (o que deveria ser verdade) e o que foi encontrado hoje. Lista completa em `backlog.csv`.", ""]
        for i, a in enumerate(bl[:15], 1):
            hoje_txt = _curto(a.get("evidencia"))
            L.append(f"{i}. **{a['titulo']}**" + (f": hoje, {hoje_txt}" if hoje_txt else "") +
                     f" ({ROTULO[a['pilar']]}, {_ac(a['gravidade'])}, esforço {_ac(a.get('esforco', 'baixo'))}, `{a['id']}`)")
    else:
        L.append("Nenhuma falha aberta nas ferramentas que rodaram.")
    for p in comum.PILARES:
        fal = [a for a in bl if a["pilar"] == p]
        if not fal:
            continue
        L += ["", f"## {ROTULO[p]}", ""]
        for a in fal:
            L.append(f"### {a['titulo']} (`{a['id']}`, {_ac(a['gravidade'])})")
            L.append(f"- Achado: {a.get('evidencia') or a['titulo']} (fonte: {_fonte(a, arq)}; {len(a.get('urls') or [])} URL(s))")
            if a.get("causa"):
                L.append(f"- Causa: {a['causa']}")
            L.append(f"- Correção: {a.get('correcao') or 'a definir'}")
            L.append(f"- Esforço: {_ac(a.get('esforco', 'baixo'))}")
            if a.get("urls"):
                L.append(f"- URLs: {_urls(a['urls'])}")
            L.append("")
    bem = [a for a in cons["achados"] if a["estado"] == "ok" and a["gravidade"] in ("critico", "importante")]
    L += ["## O que está bem", ""]
    L += [f"- {a['titulo']} ({a.get('ferramenta', '?')})" for a in bem[:15]] or ["- Nada de crítico ou importante passou ainda."]
    if len(bem) > 15:
        L.append(f"- e mais {len(bem) - 15}")
    av = [a for a in cons["achados"] if a["estado"] == "aviso"]
    L += ["", "## Avisos", ""]
    L += [f"- {a['titulo']}" + (f": {a['evidencia'][:200]}" if a.get("evidencia") else "") + f" ({a.get('ferramenta', '?')})"
          for a in av[:20]] or ["- Nenhum."]
    if len(av) > 20:
        L.append(f"- e mais {len(av) - 20}")
    L += ["", "## O que não dá para prometer", ""] + [f"- {t}" for t in NAO_PROMETER]
    with open(caminho, "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")


def gerar_saidas(pasta, medicao, cons, gravar_json=True):
    """Escreve 00-auditoria.md, backlog.csv e (opcional) auditoria.json."""
    if gravar_json:
        comum.salvar_json(os.path.join(pasta, "medicoes", medicao, "auditoria.json"), cons)
    md, csvp = os.path.join(pasta, "00-auditoria.md"), os.path.join(pasta, "backlog.csv")
    escrever_md(md, cons)
    escrever_backlog(csvp, cons["achados"])
    return md, csvp


# ---------------------------------------------------------------- auditar

def montar_comandos(a, url, med, so):
    """{ferramenta: (comando, timeout, [arquivos de saída])} só do que foi pedido."""
    cmds = {}
    py = sys.executable or "python3"
    if "sonda" in so:
        c = [py, script("sonda"), url, "--json", os.path.join(med, "sonda.json")]
        if a.sem_gsc:
            c.append("--sem-gsc")
        cmds["sonda"] = (c, 900)
    if "rastreio" in so:
        n = 30 if a.rapido else a.max_paginas
        cmds["rastreio"] = ([py, script("rastreio"), url, "--max-paginas", str(n), "--json", os.path.join(med, "rastreio.json"),
                             "--csv", os.path.join(med, "rastreio.csv")], 3600)
    if "schema" in so:
        n = 5 if a.rapido else 25
        cmds["schema"] = ([py, script("schema"), url, "--max-paginas", str(n), "--json", os.path.join(med, "schema.json")], 900)
    if "velocidade" in so and not a.rapido:
        c = [py, script("velocidade"), url, "--json", os.path.join(med, "velocidade.json")]
        if a.sem_psi:
            c.append("--sem-psi")
        cmds["velocidade"] = (c, 900)
    return cmds


def tarefa_ferramenta(nome, cmd, timeout, med, resultado):
    arq = os.path.join(med, ARQ_FERRAMENTA[nome])
    if not os.path.exists(cmd[1]):
        resultado[nome] = ("nao_rodou", f"script {os.path.basename(cmd[1])} ainda não existe")
        return
    rc, falha = rodar_proc(cmd, os.path.join(med, "logs", nome + ".log"), timeout)
    d = ler_json(arq) if os.path.exists(arq) else None
    if isinstance(d, dict) and isinstance(d.get("achados"), list):
        resultado[nome] = ("ok", d)
    elif falha:
        resultado[nome] = ("nao_rodou", falha)
    elif d is not None:
        resultado[nome] = ("nao_rodou", "JSON fora do contrato (sem lista 'achados')")
    else:
        resultado[nome] = ("nao_rodou", f"falhou (código {rc}), sem JSON; veja logs/{nome}.log")


def tarefa_gsc(url, pasta, med, marca, resultado):
    """gsc.py inicio (só leitura) e, se gerar gsc-*.json, oportunidades.py."""
    py = sys.executable or "python3"
    import shutil
    import time
    gsc_py = script("gsc")
    if not os.path.exists(gsc_py):
        resultado["gsc"] = ("nao_rodou", "script gsc.py não existe")
        return
    host = (urlparse(url).hostname or "").lower()
    dominio = host[4:] if host.startswith("www.") else host
    inicio = time.time() - 2
    cmd = [py, gsc_py, "inicio", dominio, "--pasta", pasta]
    if marca:
        cmd += ["--marca", marca]
    rc, falha = rodar_proc(cmd, os.path.join(med, "logs", "gsc.log"), 600)
    motivos = {2: "sem autenticação ou sem escopo no Search Console", 3: "propriedade aguardando verificação humana",
               4: "a conta autorizada não tem acesso à propriedade"}
    achados_gsc = []
    base = os.path.join(pasta, "medicoes")
    if os.path.isdir(base):
        for raiz, _, nomes in os.walk(base):
            for n in nomes:
                p = os.path.join(raiz, n)
                if re.match(r"^gsc-\d{4}-\d{2}-\d{2}\.json$", n) and os.path.getmtime(p) >= inicio and os.path.dirname(p) != med:
                    achados_gsc.append(p)
    achados_gsc += [os.path.join(med, n) for n in os.listdir(med) if re.match(r"^gsc-\d{4}-\d{2}-\d{2}\.json$", n)]
    if not achados_gsc:
        resultado["gsc"] = ("nao_rodou", falha or motivos.get(rc, f"sem dados (código {rc}); veja logs/gsc.log"))
        return
    arq = achados_gsc[0]
    if os.path.dirname(arq) != med:
        shutil.copy(arq, os.path.join(med, os.path.basename(arq)))
        arq = os.path.join(med, os.path.basename(arq))
        resumo = os.path.join(os.path.dirname(achados_gsc[0]), "gsc-resumo.md")
        if os.path.exists(resumo):
            shutil.copy(resumo, os.path.join(med, "gsc-resumo.md"))
    resultado["gsc"] = ("ok", {"arquivo": os.path.basename(arq)})
    op = script("oportunidades")
    if not os.path.exists(op):
        resultado["oportunidades"] = ("nao_rodou", "script oportunidades.py ainda não existe")
        return
    cmd = [py, op, "--gsc", arq, "--json", os.path.join(med, "oportunidades.json"), "--md", os.path.join(med, "oportunidades.md")]
    t = {}
    tarefa_ferramenta("oportunidades", cmd, 600, med, t)
    resultado["oportunidades"] = t["oportunidades"]


def cmd_auditar(a):
    comum.utf8()
    url = comum.normalizar_alvo(a.url)
    if not url:
        print("URL inválida.")
        return 1
    pasta = os.path.abspath(a.pasta)
    so = set(x.strip() for x in a.so.split(",")) if a.so else {"sonda", "rastreio", "schema", "velocidade", "gsc"}
    desconhecidas = so - {"sonda", "rastreio", "schema", "velocidade", "gsc"}
    if desconhecidas:
        print(f"Ferramenta desconhecida em --so: {', '.join(sorted(desconhecidas))}")
        return 1
    if a.sem_gsc:
        so.discard("gsc")
    med = criar_medicao(pasta)
    medicao = os.path.basename(med)
    print(f"Auditoria de {url}\nMedição: {med}\n")
    cmds = montar_comandos(a, url, med, so)
    resultado, threads = {}, []
    for nome, (cmd, tmo) in cmds.items():
        t = threading.Thread(target=tarefa_ferramenta, args=(nome, cmd, tmo, med, resultado), daemon=True)
        threads.append(t)
        t.start()
    if "gsc" in so:
        t = threading.Thread(target=tarefa_gsc, args=(url, pasta, med, a.marca, resultado), daemon=True)
        threads.append(t)
        t.start()
    for t in threads:
        t.join()
    jsons, nao_rodou, arquivos = {}, {}, {}
    for nome in ORDEM_FERRAMENTAS + ["gsc"]:
        if nome not in resultado:
            continue
        est, val = resultado[nome]
        if est == "ok" and nome != "gsc":
            jsons[nome] = val
            arquivos[nome] = f"medicoes/{medicao}/{ARQ_FERRAMENTA[nome]}"
            print(f"  rodou: {nome}")
        elif est == "ok":
            arquivos["gsc"] = f"medicoes/{medicao}/{val['arquivo']}"
            print(f"  rodou: gsc ({val['arquivo']})")
        else:
            nao_rodou[nome] = val
            print(f"  não rodou: {nome}: {val}")
    if a.rapido:
        nao_rodou.setdefault("velocidade", "pulada no modo --rapido")
    cons = consolidar(jsons, nao_rodou, url, arquivos=arquivos)
    md, csvp = gerar_saidas(pasta, medicao, cons)
    resumo(cons, md, csvp, os.path.join(med, "auditoria.json"))
    return 0


def resumo(cons, md, csvp, js):
    n = cons["placar"]["nota"]
    print(f"\nNota geral: {n if n is not None else 'sem dados'}/100 ({cons['placar']['passa']}/{cons['placar']['total']})")
    for p in comum.PILARES:
        pl = cons["dados"]["por_pilar"][p]
        if pl["total"]:
            print(f"  {ROTULO[p]:<11} {pl['nota']:>3}/100  {pl['passa']}/{pl['total']}  críticos abertos: {pl['criticos_abertos']}")
    print(f"\nGerado:\n  {md}\n  {csvp}\n  {js}")


# ---------------------------------------------------------------- comparar

def _estados(achados):
    """id -> pior estado (falha > aviso > ok) e dados do achado."""
    ordem = {"falha": 2, "aviso": 1, "ok": 0}
    out = {}
    for a in achados:
        k = a["id"]
        if k not in out or ordem[a["estado"]] > ordem[out[k]["estado"]]:
            out[k] = a
    return out


def comparar_dados(antes, depois):
    ea, ed = _estados(achados_de(antes)), _estados(achados_de(depois))
    r = {"corrigidos": [], "regressoes": [], "novos": [], "sumidos": []}
    for k, d in ed.items():
        a = ea.get(k)
        if a is None:
            if d["estado"] == "falha":
                r["novos"].append(d)
        elif a["estado"] == "falha" and d["estado"] == "ok":
            r["corrigidos"].append(d)
        elif a["estado"] == "ok" and d["estado"] == "falha":
            r["regressoes"].append(d)
    for k, a in ea.items():
        if k not in ed and a["estado"] == "falha":
            r["sumidos"].append(a)
    pa, pd = comum.placar(achados_de(antes)), comum.placar(achados_de(depois))
    r["geral"] = (pa["nota"], pd["nota"])
    r["pilares"] = {}
    for p in comum.PILARES:
        x = comum.placar([a for a in achados_de(antes) if a["pilar"] == p])["nota"]
        y = comum.placar([a for a in achados_de(depois) if a["pilar"] == p])["nota"]
        if x is not None or y is not None:
            r["pilares"][p] = (x, y)
    return r


def _var(x, y):
    if x is None or y is None:
        return f"{'-' if x is None else x} → {'-' if y is None else y}"
    return f"{x} → {y} ({y - x:+d})"


def md_comparacao(r, antes, depois, ca, cd):
    L = ["# Comparação de medições", "", f"- Antes: `{ca}` ({antes.get('data', '?')})", f"- Depois: `{cd}` ({depois.get('data', '?')})", "",
         f"## Nota geral: {_var(*r['geral'])}", "", "| Pilar | Nota |", "|---|---|"]
    L += [f"| {ROTULO[p]} | {_var(x, y)} |" for p, (x, y) in r["pilares"].items()]
    for chave, titulo in (("corrigidos", "Corrigidos (falha → ok)"), ("regressoes", "Regressões (ok → falha)"),
                          ("novos", "Novos (falhas que não existiam)"), ("sumidos", "Sumidos (falhas que a nova medição não traz mais)")):
        L += ["", f"## {titulo}: {len(r[chave])}", ""]
        L += [f"- `{a['id']}` {a['titulo']} ({a['gravidade']})" for a in r[chave]] or ["- Nenhum."]
    return "\n".join(L) + "\n"


def cmd_comparar(a):
    comum.utf8()
    antes, depois = ler_json(a.antes), ler_json(a.depois)
    if not isinstance(antes, dict) or not isinstance(depois, dict) or "achados" not in antes or "achados" not in depois:
        print("Os dois arquivos precisam ser JSON no contrato (com 'achados').")
        return 1
    r = comparar_dados(antes, depois)
    texto = md_comparacao(r, antes, depois, a.antes, a.depois)
    if a.md:
        os.makedirs(os.path.dirname(os.path.abspath(a.md)), exist_ok=True)
        with open(a.md, "w", encoding="utf-8") as fh:
            fh.write(texto)
        print(f"Salvo em {a.md}")
    print(texto)
    return 0


# ---------------------------------------------------------------- relatorio

def cmd_relatorio(a):
    comum.utf8()
    pasta = os.path.abspath(a.pasta)
    medicao = a.medicao or medicao_mais_recente(pasta)
    med = os.path.join(pasta, "medicoes", medicao) if medicao else None
    if not med or not os.path.isdir(med):
        print(f"Nenhuma medição encontrada em {os.path.join(pasta, 'medicoes')}.")
        return 1
    jsons, arquivos = {}, {}
    for nome, arq in ARQ_FERRAMENTA.items():
        d = ler_json(os.path.join(med, arq))
        if isinstance(d, dict) and isinstance(d.get("achados"), list):
            jsons[nome] = d
            arquivos[nome] = f"medicoes/{medicao}/{arq}"
    if not jsons:
        print(f"Nenhum JSON de ferramenta em {med}.")
        return 1
    anterior = ler_json(os.path.join(med, "auditoria.json")) or {}
    antigo = anterior.get("dados", {}) if isinstance(anterior, dict) else {}
    nao_rodou = {f: m for f, m in antigo.get("nao_rodou", {}).items() if f not in jsons}
    if "gsc" in antigo.get("arquivos", {}):
        arquivos["gsc"] = antigo["arquivos"]["gsc"]
    alvo = anterior.get("alvo") or next(iter(jsons.values())).get("alvo", "?")
    cons = consolidar(jsons, nao_rodou, alvo, data=anterior.get("data"), arquivos=arquivos)
    md, csvp = gerar_saidas(pasta, medicao, cons, gravar_json=False)
    resumo(cons, md, csvp, os.path.join(med, "auditoria.json"))
    return 0


# ---------------------------------------------------------------- checar

def cmd_checar(a):
    comum.utf8()
    v = sys.version_info
    ok_py = v >= (3, 9)
    print(f"Python {v.major}.{v.minor}.{v.micro}: {'OK' if ok_py else 'FALHA (precisa de 3.9 ou mais)'}")
    print("Scripts:")
    for n in ("comum", "sonda", "rastreio", "schema", "velocidade", "oportunidades", "geo", "gsc", "estado", "seo_scale"):
        print(f"  {n}.py: {'existe' if os.path.exists(script(n)) else 'FALTA'}")
    cred = False
    try:
        import gsc
        cred = bool(gsc.credencial_env()) or os.path.exists(gsc.caminho_token())
    except Exception:
        cred = any(os.environ.get(k) for k in ("SEO_GOOGLE_CLIENT_ID", "SEO_GOOGLE_REFRESH_TOKEN"))
    print(f"Credenciais do Search Console: {'sim' if cred else 'não'}")
    psi = any(os.environ.get(k) for k in ("SEO_PSI_KEY", "PSI_API_KEY", "PAGESPEED_API_KEY", "GOOGLE_PSI_KEY"))
    print(f"Chave do PageSpeed Insights: {'sim' if psi else 'não (roda sem chave com limite baixo, ou use --sem-psi)'}")
    r = comum.cabeca("https://www.google.com", seguir=True, timeout=10)
    print(f"Internet (HEAD https://www.google.com): {'OK' if r.status else 'sem acesso (' + r.erro[:60] + ')'}")
    return 0 if ok_py else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="SEO Scale: orquestrador de auditoria SEO + GEO")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("auditar", help="roda as ferramentas e consolida nota e backlog")
    p.add_argument("url")
    p.add_argument("--pasta", required=True, help="pasta do projeto (ex.: cliente/seo)")
    p.add_argument("--max-paginas", type=int, default=200)
    p.add_argument("--rapido", action="store_true", help="sonda + rastreio (30) + schema (5), sem PSI")
    p.add_argument("--sem-psi", action="store_true")
    p.add_argument("--sem-gsc", action="store_true")
    p.add_argument("--marca", default="", help="termos de marca separados por vírgula")
    p.add_argument("--so", default="", help="lista: sonda,rastreio,schema,velocidade,gsc")
    p.set_defaults(f=cmd_auditar)
    p = sp.add_parser("comparar", help="compara duas medições")
    p.add_argument("antes")
    p.add_argument("depois")
    p.add_argument("--md")
    p.set_defaults(f=cmd_comparar)
    p = sp.add_parser("relatorio", help="regenera 00-auditoria.md e backlog.csv de uma medição, sem rede")
    p.add_argument("pasta")
    p.add_argument("--medicao")
    p.set_defaults(f=cmd_relatorio)
    p = sp.add_parser("checar", help="diagnóstico do ambiente")
    p.set_defaults(f=cmd_checar)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
