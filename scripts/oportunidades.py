#!/usr/bin/env python3
"""Oportunidades a partir do Search Console (pilares conteudo e tecnico do SEO Scale).

Lê o JSON bruto do `gsc.py puxar` OU os CSVs exportados da interface (Consultas.csv e Páginas.csv,
cabeçalhos em português ou inglês) e cruza os dados em achados no contrato do `comum.Relatorio`.

Uso:
  python3 scripts/oportunidades.py --gsc medicoes/AAAA-MM-DD/gsc-AAAA-MM-DD.json [--marca a,b]
      [--pais bra] [--md SAIDA.md] [--json SAIDA.json]
  python3 scripts/oportunidades.py --csv-consultas Consultas.csv --csv-paginas Paginas.csv --marca a,b

Análises: a) marca x não-marca · b) zona de ataque · c) lacuna de CTR · d) canibalização ·
e) zero clique e decaimento · f) consultas em ascensão · g) hosts e protocolos · h) parâmetros e
placeholders · i) mercado (país). Análises que dependem de chaves ausentes no insumo são puladas e
listadas nas limitações. Só leitura: não chama rede.
"""
import argparse, csv, json, os, re, sys
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import Relatorio, PLACEHOLDER, utf8, hoje  # noqa: E402

# Curva de CTR esperado por posição (orgânico, média de estudos públicos de CTR por posição).
# É ESTIMATIVA e propositalmente conservadora: o CTR real varia com intenção da busca, tela de
# resultados (AI Overview, mapa, anúncios), dispositivo e marca. Serve para ordenar, nunca como meta.
CURVA_CTR = [(1, 0.25), (2, 0.13), (3, 0.09), (4, 0.06), (5, 0.05), (6, 0.04), (7, 0.03), (8, 0.025),
             (9, 0.02), (10, 0.018), (11, 0.015), (12, 0.012), (13, 0.010), (14, 0.009), (15, 0.008),
             (16, 0.007), (17, 0.006), (18, 0.005), (19, 0.0045), (20, 0.004)]

MIN_IMP_ATAQUE = 50        # impressões mínimas para entrar na zona de ataque
POS_ALVO_ATAQUE = 7        # posição conservadora usada para estimar o ganho da zona de ataque
MIN_IMP_LACUNA = 100       # lei 7: amostra pequena não prova
FRACAO_LACUNA = 0.6        # só aponta se o CTR real for menor que 60% do esperado
MIN_IMP_CANIB = 50         # impressões mínimas da consulta para checar canibalização
FRACAO_CANIB = 0.10        # cada página precisa de ≥10% das impressões da consulta
MIN_IMP_ZERO = 50
MIN_CLIQUES_DECAI = 20     # cliques mínimos na janela anterior
QUEDA_DECAI = 0.30         # queda mínima de 30%
MIN_IMP_ASCENSAO = 50
FATOR_ASCENSAO = 2.0
LIMITE_TABELA = 15


# ---------------------------------------------------------------- utilitários

def num(v):
    """Número no formato do Search Console ("275 mil", "1.110", "8,9", "1,23%"). Copiado de triagem_gsc.py."""
    v = (v or "").strip().replace("%", "").replace(" ", "").lower()
    if not v:
        return None
    mult = 1
    if v.endswith("mil"):
        mult, v = 1000, v[:-3]
    if "," in v and "." in v:
        v = v.replace(".", "").replace(",", ".")
    elif "," in v:
        v = v.replace(",", ".")
    elif v.count(".") == 1 and len(v.split(".")[1]) == 3 and mult == 1:
        v = v.replace(".", "")
    return float(v) * mult


def br(x, casas=0):
    s = f"{x:,.{casas}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def pc(x):
    return br(x * 100, 1) + "%"


def ctr_esperado(pos):
    """CTR esperado por posição decimal, interpolando linearmente a CURVA_CTR."""
    if pos <= CURVA_CTR[0][0]:
        return CURVA_CTR[0][1]
    if pos >= CURVA_CTR[-1][0]:
        return CURVA_CTR[-1][1]
    for (p0, c0), (p1, c1) in zip(CURVA_CTR, CURVA_CTR[1:]):
        if p0 <= pos <= p1:
            return c0 + (c1 - c0) * (pos - p0) / (p1 - p0)
    return CURVA_CTR[-1][1]


def eh_marca(texto, termos):
    t = texto.lower().replace(" ", "").replace("-", "")
    return any(m in t for m in termos)


def termos_de(marca):
    return [m.strip().lower().replace(" ", "").replace("-", "") for m in (marca or "").split(",") if m.strip()]


def chave(r):
    return r["keys"][0]


def tabela(cab, linhas):
    if not linhas:
        return ["(nenhum caso)", ""]
    out = ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    out += ["| " + " | ".join(str(c) for c in l) + " |" for l in linhas]
    return out + [""]


# ---------------------------------------------------------------- leitura dos insumos

def _norm_cab(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def ler_csv(caminho):
    """CSV da interface do Search Console -> linhas no formato da API (keys, clicks, impressions, ctr, position)."""
    with open(caminho, encoding="utf-8-sig", newline="") as f:
        amostra = f.read(4096)
        f.seek(0)
        delim = ";" if amostra.split("\n")[0].count(";") > amostra.split("\n")[0].count(",") else ","
        leitor = csv.reader(f, delimiter=delim)
        cab = [_norm_cab(c) for c in next(leitor, [])]
        def col(*nomes):
            for n in nomes:
                if n in cab:
                    return cab.index(n)
            return None
        ic = col("cliques", "clicks")
        ii = col("impressões", "impressoes", "impressions")
        ip = col("posição", "posicao", "position")
        if ic is None or ii is None:
            raise ValueError(f"{caminho}: cabeçalho sem Cliques/Impressões (vi: {', '.join(cab)})")
        linhas = []
        for r in leitor:
            if not r or not r[0].strip() or len(r) <= max(ic, ii):
                continue
            c, i = num(r[ic]), num(r[ii])
            p = num(r[ip]) if ip is not None and len(r) > ip else None
            if c is None or i is None:
                continue
            linhas.append({"keys": [r[0].strip()], "clicks": c, "impressions": i,
                           "ctr": (c / i) if i else 0.0, "position": p if p is not None else 0.0})
    return linhas


def carregar(args):
    """Devolve o dicionário de dados no formato do `gsc.py puxar`."""
    dados = {}
    if args.gsc:
        with open(args.gsc, encoding="utf-8") as f:
            dados = json.load(f)
    if args.csv_consultas:
        dados["consultas_90d"] = ler_csv(args.csv_consultas)
    if args.csv_paginas:
        dados["paginas_90d"] = ler_csv(args.csv_paginas)
    if not dados.get("total_90d") and dados.get("paginas_90d"):
        pg = dados["paginas_90d"]
        c, i = sum(r["clicks"] for r in pg), sum(r["impressions"] for r in pg)
        dados["total_90d"] = {"clicks": c, "impressions": i, "ctr": c / i if i else 0, "position": 0,
                              "_origem": "soma das páginas"}
    if not dados.get("propriedade"):
        dados["propriedade"] = "CSV do Search Console"
    return dados


# ---------------------------------------------------------------- análises

def analisar(dados, marca=None, pais=None):
    termos = termos_de(marca) or [t for t in (dados.get("marca_termos") or [])]
    rel = Relatorio("oportunidades", dados.get("propriedade", "?"), silencioso=True)
    ops = []          # oportunidades para o Top 10
    puladas = []      # análises sem insumo
    rel.dados = {"marca_termos": termos, "pais_esperado": pais}

    consultas = dados.get("consultas_90d") or []
    paginas = dados.get("paginas_90d") or []
    cp = dados.get("consulta_pagina_90d") or []
    tot = dados.get("total_90d") or {}

    def oport(tipo, alvo, achado, causa, correcao, esforco, ganho):
        if ganho and ganho >= 1:
            ops.append({"tipo": tipo, "alvo": alvo, "achado": achado, "causa": causa, "correcao": correcao,
                        "esforco": esforco, "cliques_potenciais": round(ganho)})

    # a) marca x não-marca
    if consultas:
        c_m = sum(r["clicks"] for r in consultas if eh_marca(chave(r), termos))
        i_m = sum(r["impressions"] for r in consultas if eh_marca(chave(r), termos))
        c_l = sum(r["clicks"] for r in consultas)
        i_l = sum(r["impressions"] for r in consultas)
        c_n, i_n = c_l - c_m, i_l - i_m
        anon = None
        if tot.get("clicks") is not None:
            anon = max(0, tot["clicks"] - c_l)
        rel.dados["marca"] = {"cliques_marca": c_m, "cliques_nao_marca": c_n, "impressoes_marca": i_m,
                              "impressoes_nao_marca": i_n, "cliques_total": tot.get("clicks"),
                              "cliques_anonimos": anon}
        ev = (f"Marca: {br(c_m)} cliques e {br(i_m)} impressões; não-marca: {br(c_n)} cliques e {br(i_n)} impressões "
              f"(consultas listadas, 90 dias).")
        if not termos:
            ev += " Sem termos de marca informados (--marca): tudo foi contado como não-marca."
        if anon is not None:
            ev += f" {br(anon)} cliques ficam em consultas anônimas (total da propriedade menos as consultas listadas)."
        rel.add("MARCA_NAO_MARCA", "conteudo", "info", True, "Marca x não-marca", ev)
        if c_l >= 20 and termos:
            dep = c_m / c_l > 0.7
            rel.add("DEPENDENCIA_MARCA", "conteudo", "importante", not dep,
                    "A busca orgânica depende da marca",
                    f"{pc(c_m / c_l)} dos cliques listados vêm de consultas com a marca"
                    + (": o site quase não é achado por quem ainda não o conhece." if dep else "."),
                    correcao="Páginas donas de termos de serviço (fundo de funil) e guias de pergunta real; ver references/conteudo.md.",
                    esforco="alto")
    else:
        puladas.append("marca x não-marca, zona de ataque, lacuna por consulta, ascensão (sem consultas_90d)")

    nao_marca = [r for r in consultas if not eh_marca(chave(r), termos)]

    # b) zona de ataque
    if consultas:
        zona = []
        for r in nao_marca:
            if 8 <= r["position"] <= 20 and r["impressions"] >= MIN_IMP_ATAQUE:
                ganho = max(0.0, r["impressions"] * ctr_esperado(POS_ALVO_ATAQUE) - r["clicks"])
                zona.append({"consulta": chave(r), "impressoes": r["impressions"], "cliques": r["clicks"],
                             "posicao": round(r["position"], 1), "cliques_potenciais": round(ganho)})
        zona.sort(key=lambda z: -z["cliques_potenciais"])
        rel.dados["zona_ataque"] = zona
        rel.add("ZONA_ATAQUE", "conteudo", "importante", not zona,
                "Consultas sem marca nas posições 8 a 20",
                f"{len(zona)} consultas com ≥{MIN_IMP_ATAQUE} impressões; as 3 maiores: "
                + "; ".join(f"{z['consulta']} (pos {br(z['posicao'], 1)}, {br(z['impressoes'])} imp.)" for z in zona[:3]) if zona else "Nenhuma consulta nessa faixa.",
                urls=[z["consulta"] for z in zona[:20]],
                correcao="Reescrever título, primeiro parágrafo e respostas da página dona do termo e reforçar link interno antes de criar página nova.",
                esforco="medio")
        for z in zona[:15]:
            oport("zona de ataque", z["consulta"],
                  f"\"{z['consulta']}\": posição {br(z['posicao'], 1)}, {br(z['impressoes'])} impressões, {br(z['cliques'])} cliques (consultas_90d)",
                  "está na página 2 ou no pé da página 1: conteúdo ou link interno insuficiente para o termo",
                  f"reforçar a página dona do termo (título, resposta direta, links internos) para chegar perto da posição {POS_ALVO_ATAQUE}",
                  "medio", z["cliques_potenciais"])

    # c) lacuna de CTR
    def lacunas(linhas, rotulo):
        out = []
        for r in linhas:
            if r["position"] and r["position"] <= 10 and r["impressions"] >= MIN_IMP_LACUNA:
                esp = ctr_esperado(r["position"])
                real = r["clicks"] / r["impressions"] if r["impressions"] else 0
                if real < esp * FRACAO_LACUNA:
                    ganho = (esp - real) * r["impressions"] * 0.5
                    out.append({rotulo: chave(r), "impressoes": r["impressions"], "cliques": r["clicks"],
                                "posicao": round(r["position"], 1), "ctr_real": round(real, 4),
                                "ctr_esperado": round(esp, 4), "cliques_potenciais": round(ganho)})
        return sorted(out, key=lambda x: -x["cliques_potenciais"])

    if paginas or consultas:
        lac_p = lacunas(paginas, "pagina")
        lac_q = lacunas(nao_marca, "consulta")
        rel.dados["lacuna_ctr_paginas"], rel.dados["lacuna_ctr_consultas"] = lac_p, lac_q
        total_l = len(lac_p) + len(lac_q)
        rel.add("LACUNA_CTR", "conteudo", "importante", total_l == 0,
                "CTR abaixo do esperado para a posição (página 1)",
                f"{len(lac_p)} páginas e {len(lac_q)} consultas sem marca com posição ≤10, ≥{MIN_IMP_LACUNA} impressões e CTR "
                f"abaixo de {int(FRACAO_LACUNA * 100)}% do esperado (curva estimada). Lei 7: antes de culpar o título, "
                "olhe a tela de resultados (AI Overview, mapa, anúncios).",
                urls=[x["pagina"] for x in lac_p[:20]],
                correcao="Pesquisar o termo no Google e ver a tela; se for só o snippet, reescrever título e descrição e medir 28 dias depois.",
                esforco="baixo")
        causa = ("a tela de resultados (AI Overview, mapa, anúncios) pode estar tirando o clique, ou o título não responde "
                 "à busca; confirmar pesquisando o termo antes de reescrever (lei 7)")
        for x in lac_p[:10]:
            oport("lacuna de CTR", x["pagina"],
                  f"{x['pagina']}: pos {br(x['posicao'], 1)}, CTR {pc(x['ctr_real'])} contra ~{pc(x['ctr_esperado'])} esperado, {br(x['impressoes'])} imp. (paginas_90d)",
                  causa, "ver a tela de resultados; se o snippet for o problema, reescrever título e descrição", "baixo",
                  x["cliques_potenciais"])
        for x in lac_q[:10]:
            oport("lacuna de CTR", x["consulta"],
                  f"\"{x['consulta']}\": pos {br(x['posicao'], 1)}, CTR {pc(x['ctr_real'])} contra ~{pc(x['ctr_esperado'])} esperado, {br(x['impressoes'])} imp. (consultas_90d)",
                  causa, "ver a tela de resultados; ajustar título e descrição da página que responde", "baixo",
                  x["cliques_potenciais"])
    else:
        puladas.append("lacuna de CTR (sem páginas nem consultas)")

    # d) canibalização
    if cp:
        por_q = {}
        for r in cp:
            if len(r["keys"]) >= 2 and not eh_marca(r["keys"][0], termos):
                por_q.setdefault(r["keys"][0], []).append(r)
        canib = []
        for qry, rs in por_q.items():
            ti = sum(r["impressions"] for r in rs)
            if ti < MIN_IMP_CANIB:
                continue
            fortes = [r for r in rs if r["impressions"] >= FRACAO_CANIB * ti]
            if len(fortes) >= 2:
                tc = sum(r["clicks"] for r in rs)
                melhor = min(r["position"] for r in fortes)
                ganho = max(0.0, ti * ctr_esperado(melhor) - tc) * 0.5
                canib.append({"consulta": qry, "impressoes": ti, "cliques": tc, "melhor_posicao": round(melhor, 1),
                              "paginas": [{"pagina": r["keys"][1], "impressoes": r["impressions"],
                                           "cliques": r["clicks"], "posicao": round(r["position"], 1)}
                                          for r in sorted(fortes, key=lambda r: -r["impressions"])],
                              "cliques_potenciais": round(ganho)})
        canib.sort(key=lambda c: -c["impressoes"])
        rel.dados["canibalizacao"] = canib
        rel.add("CANIBALIZACAO", "conteudo", "importante", not canib,
                "Duas ou mais páginas disputam a mesma consulta",
                f"{len(canib)} consultas sem marca com 2+ páginas, cada uma com ≥{int(FRACAO_CANIB * 100)}% das impressões: "
                + "; ".join(f"{c['consulta']} ({len(c['paginas'])} páginas)" for c in canib[:3]) if canib else "Nenhuma consulta com disputa entre páginas (consulta_pagina_90d).",
                urls=sorted({p["pagina"] for c in canib for p in c["paginas"]})[:50],
                correcao="Escolher uma página dona do termo, apontar as outras para ela com link interno e canonical ou redirect 301, e diferenciar a intenção do que ficar.",
                esforco="medio")
        for c in canib[:10]:
            oport("canibalização", c["consulta"],
                  f"\"{c['consulta']}\": {len(c['paginas'])} páginas dividem {br(c['impressoes'])} impressões (consulta_pagina_90d)",
                  "duas páginas com a mesma intenção; o Google alterna entre elas e nenhuma sobe",
                  "definir a página dona, consolidar ou redirecionar as outras e ajustar links internos", "medio",
                  c["cliques_potenciais"])
    else:
        puladas.append("canibalização (sem consulta_pagina_90d)")

    # e) zero clique e decaimento
    if paginas:
        zero = [{"pagina": chave(r), "impressoes": r["impressions"], "posicao": round(r["position"], 1)}
                for r in paginas if r["clicks"] == 0 and r["impressions"] >= MIN_IMP_ZERO]
        zero.sort(key=lambda z: -z["impressoes"])
        rel.dados["zero_clique"] = zero
        rel.add("ZERO_CLIQUE", "conteudo", "menor", not zero, "Páginas com impressão e zero clique",
                f"{len(zero)} páginas com ≥{MIN_IMP_ZERO} impressões e nenhum clique em 90 dias."
                if zero else "Nenhuma página com impressão relevante e zero clique.",
                urls=[z["pagina"] for z in zero[:30]],
                correcao="Reescrever título, primeiro parágrafo e respostas; se a posição for ruim, reforçar link interno.",
                esforco="baixo")
        for z in zero[:10]:
            ganho = z["impressoes"] * ctr_esperado(max(z["posicao"], 1)) * 0.5
            oport("zero clique", z["pagina"],
                  f"{z['pagina']}: {br(z['impressoes'])} impressões, 0 cliques, pos {br(z['posicao'], 1)} (paginas_90d)",
                  "título ou resposta não casam com a busca, ou a posição é fraca demais para ser clicada",
                  "reescrever título/descrição e a resposta direta do topo", "baixo", ganho)
    else:
        puladas.append("zero clique (sem paginas_90d)")

    p28, p28a = dados.get("paginas_28d"), dados.get("paginas_28d_anterior")
    if p28 is not None and p28a is not None:
        agora = {chave(r): r for r in p28}
        decai = []
        for r in p28a:
            antes = r["clicks"]
            if antes < MIN_CLIQUES_DECAI:
                continue
            dep = agora.get(chave(r), {}).get("clicks", 0)
            if dep <= antes * (1 - QUEDA_DECAI):
                decai.append({"pagina": chave(r), "cliques_antes": antes, "cliques_agora": dep,
                              "queda": round(1 - dep / antes, 3)})
        decai.sort(key=lambda d: -(d["cliques_antes"] - d["cliques_agora"]))
        rel.dados["decaimento"] = decai
        rel.add("DECAIMENTO", "conteudo", "importante", not decai, "Páginas que perderam cliques (28 dias contra os 28 anteriores)",
                f"{len(decai)} páginas perderam ≥{int(QUEDA_DECAI * 100)}% dos cliques (mínimo {MIN_CLIQUES_DECAI} cliques antes): "
                + "; ".join(f"{d['pagina']} ({d['cliques_antes']:.0f}→{d['cliques_agora']:.0f})" for d in decai[:3]) if decai
                else "Nenhuma página caiu 30% ou mais com base mínima de cliques.",
                urls=[d["pagina"] for d in decai[:30]],
                correcao="Ver se mudou título, URL ou conteúdo, se há concorrente novo, tela de resultados diferente ou sazonalidade; atualizar a página.",
                esforco="medio")
        for d in decai[:10]:
            oport("decaimento", d["pagina"],
                  f"{d['pagina']}: {d['cliques_antes']:.0f}→{d['cliques_agora']:.0f} cliques (-{int(d['queda'] * 100)}%) (paginas_28d x anterior)",
                  "perda de posição ou de CTR; pode ser sazonalidade, concorrente novo, mudança de título ou de URL",
                  "comparar a página com quem passou na frente, atualizar o conteúdo e conferir redirects", "medio",
                  d["cliques_antes"] - d["cliques_agora"])
    else:
        puladas.append("decaimento (sem paginas_28d e paginas_28d_anterior)")

    # f) consultas em ascensão
    c28, c28a = dados.get("consultas_28d"), dados.get("consultas_28d_anterior")
    if c28 is not None and c28a is not None:
        antes = {chave(r): r["impressions"] for r in c28a}
        asc = []
        for r in c28:
            if eh_marca(chave(r), termos) or r["impressions"] < MIN_IMP_ASCENSAO:
                continue
            a = antes.get(chave(r), 0)
            if r["impressions"] >= FATOR_ASCENSAO * a:
                asc.append({"consulta": chave(r), "impressoes_antes": a, "impressoes_agora": r["impressions"],
                            "posicao": round(r["position"], 1)})
        asc.sort(key=lambda x: -x["impressoes_agora"])
        rel.dados["ascensao"] = asc
        rel.add("ASCENSAO", "conteudo", "info", not asc, "Consultas em ascensão",
                f"{len(asc)} consultas sem marca com impressões ≥{FATOR_ASCENSAO:g}x a janela anterior (mínimo {MIN_IMP_ASCENSAO}): "
                + "; ".join(x["consulta"] for x in asc[:5]) if asc else "Nenhuma consulta dobrou impressões com base mínima.",
                correcao="Dar à página que responde essas consultas título e resposta direta aderentes, antes que o interesse passe.",
                esforco="baixo")
    else:
        puladas.append("ascensão (sem consultas_28d e consultas_28d_anterior)")

    # g) hosts e protocolos; h) parâmetros e placeholders
    if paginas:
        hosts = {}
        for r in paginas:
            u = urlparse(chave(r))
            if u.scheme and u.netloc:
                h = hosts.setdefault((u.scheme, u.netloc.lower()), {"impressoes": 0, "cliques": 0, "paginas": []})
                h["impressoes"] += r["impressions"]; h["cliques"] += r["clicks"]; h["paginas"].append(chave(r))
        prop = dados.get("propriedade", "")
        canon = None
        if prop.startswith(("http://", "https://")):
            pu = urlparse(prop)
            canon = (pu.scheme, pu.netloc.lower())
        elif hosts:
            https = {k: v for k, v in hosts.items() if k[0] == "https"} or hosts
            canon = max(https, key=lambda k: https[k]["impressoes"])
        outros = {k: v for k, v in hosts.items() if canon and k != canon and v["impressoes"] > 0}
        rel.dados["hosts"] = [{"host": f"{k[0]}://{k[1]}", "canonico": k == canon, "impressoes": v["impressoes"],
                               "cliques": v["cliques"], "paginas": len(v["paginas"])} for k, v in hosts.items()]
        rel.add("HOST_NAO_CANONICO", "tecnico", "importante", not outros, "Páginas com impressão em host ou protocolo não canônico",
                f"Canônico presumido: {canon[0]}://{canon[1]}. Outros com impressão: "
                + "; ".join(f"{k[0]}://{k[1]} ({br(v['impressoes'])} imp., {len(v['paginas'])} páginas)" for k, v in outros.items())
                if outros else "Toda a impressão está em um único host e protocolo.",
                urls=[p for v in outros.values() for p in v["paginas"]][:30],
                correcao="Redirect 301 de http e do host alternativo (www ou sem www) para o canônico, e conferir canonical e sitemap.",
                esforco="baixo")
        for k, v in outros.items():
            oport("host", f"{k[0]}://{k[1]}",
                  f"{br(v['impressoes'])} impressões e {br(v['cliques'])} cliques em {k[0]}://{k[1]} (paginas_90d)",
                  "redirect 301 ausente ou parcial: o sinal da página se divide entre versões do site",
                  "redirect 301 para o host canônico e canonical coerente", "baixo", v["cliques"] * 0.2 + v["impressoes"] * 0.001)

        com_param = [chave(r) for r in paginas if "?" in chave(r) and r["impressions"] > 0]
        placeholder = []
        for r in paginas:
            caminho = urlparse(chave(r)).path
            if r["impressions"] > 0 and PLACEHOLDER.search(caminho.replace("-", " ").replace("_", " ").replace("/", " ")):
                placeholder.append(chave(r))
        rel.dados["urls_com_parametro"], rel.dados["urls_placeholder"] = com_param, placeholder
        rel.add("URL_PARAMETRO", "tecnico", "menor", not com_param, "URLs com parâmetro (?) aparecendo no Google",
                f"{len(com_param)} URLs com impressão e parâmetro." if com_param else "Nenhuma URL com parâmetro.",
                urls=com_param[:30], correcao="Canonical para a URL limpa e, se for tracking ou filtro, bloquear ou redirecionar.",
                esforco="baixo")
        rel.add("URL_PLACEHOLDER", "tecnico", "importante", not placeholder, "Páginas de teste ou placeholder com impressão",
                f"{len(placeholder)} URLs que parecem teste ou rascunho." if placeholder else "Nenhuma URL com cara de teste.",
                urls=placeholder[:30], correcao="Remover do índice (noindex ou 410) e tirar do sitemap, ou publicar conteúdo de verdade.",
                esforco="baixo")
    else:
        puladas.append("hosts, parâmetros e placeholders (sem paginas_90d)")

    # i) mercado errado
    paises = dados.get("pais_90d")
    if paises:
        rel.dados["paises"] = [{"pais": chave(r), "cliques": r["clicks"], "impressoes": r["impressions"]} for r in paises]
        topo = max(paises, key=lambda r: (r["impressions"], r["clicks"]))
        if pais:
            ok = chave(topo).lower() == pais.lower()
            rel.add("MERCADO_ERRADO", "conteudo", "importante", ok, "País principal da busca",
                    f"País com mais impressões: {chave(topo)} ({br(topo['impressions'])} imp., {br(topo['clicks'])} cliques); esperado: {pais}."
                    if not ok else f"O país principal é o esperado ({pais}).",
                    correcao="Conferir idioma, hreflang, segmentação internacional e termos que atraem outro mercado.",
                    esforco="medio", aviso=not ok)
        else:
            rel.add("MERCADO", "conteudo", "info", True, "País principal da busca",
                    f"País com mais impressões: {chave(topo)} ({br(topo['impressions'])} imp.). Use --pais para comparar com o esperado.")
    else:
        puladas.append("mercado (sem pais_90d)")

    ops.sort(key=lambda o: -o["cliques_potenciais"])
    rel.dados["top10"] = ops[:10]
    rel.dados["analises_puladas"] = puladas
    rel.dados["resumo"] = {"total_90d": tot, "periodo_90d": dados.get("periodo_90d"),
                           "periodo_28d": dados.get("periodo_28d")}
    return rel


# ---------------------------------------------------------------- markdown

def montar_md(rel):
    d = rel.dados
    L = [f"# Oportunidades no Search Console · {rel.alvo}", "", f"Gerado em {hoje()} por `oportunidades.py` (só leitura dos dados já puxados).", ""]
    tot = d.get("resumo", {}).get("total_90d") or {}
    if tot:
        L += [f"Total 90 dias: {br(tot.get('clicks', 0))} cliques · {br(tot.get('impressions', 0))} impressões.", ""]

    m = d.get("marca")
    if m:
        L += ["## a) Marca x não-marca", "", *tabela(["Grupo", "Cliques", "Impressões"],
              [["Marca", br(m["cliques_marca"]), br(m["impressoes_marca"])],
               ["Não-marca", br(m["cliques_nao_marca"]), br(m["impressoes_nao_marca"])]])]
        if m["cliques_anonimos"] is not None:
            L += [f"Aviso: {br(m['cliques_anonimos'])} cliques ficam em consultas anônimas (total da propriedade menos a soma das consultas listadas); não dá para classificá-los.", ""]
        if not d.get("marca_termos"):
            L += ["Aviso: nenhum termo de marca foi informado (`--marca`); tudo entrou como não-marca.", ""]

    if "zona_ataque" in d:
        L += ["## b) Zona de ataque (não-marca, posições 8 a 20)", "",
              f"Consultas com ≥{MIN_IMP_ATAQUE} impressões. Cliques potenciais = impressões × CTR esperado na posição {POS_ALVO_ATAQUE} menos cliques atuais.", "",
              *tabela(["Consulta", "Posição", "Impressões", "Cliques", "Potencial"],
                      [[z["consulta"], br(z["posicao"], 1), br(z["impressoes"]), br(z["cliques"]), "+" + br(z["cliques_potenciais"])]
                       for z in d["zona_ataque"][:LIMITE_TABELA]])]

    if "lacuna_ctr_paginas" in d:
        L += ["## c) Lacuna de CTR (posição ≤ 10)", "",
              f"Só entram casos com ≥{MIN_IMP_LACUNA} impressões e CTR abaixo de {int(FRACAO_LACUNA * 100)}% do esperado: amostra pequena não prova nada. "
              "O CTR esperado vem de uma curva estimada (ver Limitações). Potencial = metade da lacuna. "
              "**Lei 7: antes de culpar o título, olhe a tela de resultados (AI Overview, mapa, anúncios).**", "",
              "Páginas:", "",
              *tabela(["Página", "Posição", "Impressões", "CTR real", "CTR esperado", "Potencial"],
                      [[x["pagina"], br(x["posicao"], 1), br(x["impressoes"]), pc(x["ctr_real"]), pc(x["ctr_esperado"]), "+" + br(x["cliques_potenciais"])]
                       for x in d["lacuna_ctr_paginas"][:LIMITE_TABELA]]),
              "Consultas sem marca:", "",
              *tabela(["Consulta", "Posição", "Impressões", "CTR real", "CTR esperado", "Potencial"],
                      [[x["consulta"], br(x["posicao"], 1), br(x["impressoes"]), pc(x["ctr_real"]), pc(x["ctr_esperado"]), "+" + br(x["cliques_potenciais"])]
                       for x in d["lacuna_ctr_consultas"][:LIMITE_TABELA]])]

    if "canibalizacao" in d:
        L += ["## d) Canibalização", "",
              f"Consulta sem marca com ≥{MIN_IMP_CANIB} impressões em que 2+ páginas têm cada uma ≥{int(FRACAO_CANIB * 100)}% das impressões.", "",
              *tabela(["Consulta", "Impressões", "Páginas (impressões, posição)"],
                      [[c["consulta"], br(c["impressoes"]),
                        "<br>".join(f"{p['pagina']} ({br(p['impressoes'])}, {br(p['posicao'], 1)})" for p in c["paginas"])]
                       for c in d["canibalizacao"][:LIMITE_TABELA]])]

    if "zero_clique" in d:
        L += ["## e) Zero clique e decaimento", "", f"Páginas com ≥{MIN_IMP_ZERO} impressões e nenhum clique em 90 dias:", "",
              *tabela(["Página", "Impressões", "Posição"],
                      [[z["pagina"], br(z["impressoes"]), br(z["posicao"], 1)] for z in d["zero_clique"][:LIMITE_TABELA]])]
    if "decaimento" in d:
        L += [f"Decaimento: páginas que perderam ≥{int(QUEDA_DECAI * 100)}% dos cliques (28 dias contra os 28 anteriores, mínimo {MIN_CLIQUES_DECAI} cliques antes):", "",
              *tabela(["Página", "Antes", "Agora", "Queda"],
                      [[x["pagina"], br(x["cliques_antes"]), br(x["cliques_agora"]), f"{int(x['queda'] * 100)}%"] for x in d["decaimento"][:LIMITE_TABELA]])]

    if "ascensao" in d:
        L += ["## f) Consultas em ascensão", "",
              f"Impressões dos últimos 28 dias ≥ {FATOR_ASCENSAO:g}x a janela anterior, com ≥{MIN_IMP_ASCENSAO} impressões.", "",
              *tabela(["Consulta", "Antes", "Agora", "Posição"],
                      [[x["consulta"], br(x["impressoes_antes"]), br(x["impressoes_agora"]), br(x["posicao"], 1)] for x in d["ascensao"][:LIMITE_TABELA]])]

    if "hosts" in d:
        L += ["## g) Hosts e protocolos", "",
              *tabela(["Host", "Canônico?", "Páginas", "Impressões", "Cliques"],
                      [[h["host"], "sim" if h["canonico"] else "não", h["paginas"], br(h["impressoes"]), br(h["cliques"])] for h in d["hosts"]])]
        L += ["## h) Parâmetros e placeholders", "", f"URLs com `?` e impressão: {len(d['urls_com_parametro'])}", ""]
        L += [f"- {u}" for u in d["urls_com_parametro"][:LIMITE_TABELA]] + [""]
        L += [f"URLs com cara de teste ou placeholder: {len(d['urls_placeholder'])}", ""]
        L += [f"- {u}" for u in d["urls_placeholder"][:LIMITE_TABELA]] + [""]

    if "paises" in d:
        L += ["## i) Mercado (país)", "",
              *tabela(["País", "Impressões", "Cliques"], [[p["pais"], br(p["impressoes"]), br(p["cliques"])] for p in d["paises"][:10]])]
        for a in rel.achados:
            if a["id"] in ("MERCADO_ERRADO", "MERCADO") and a["estado"] != "ok":
                L += [f"Aviso: {a['evidencia']}", ""]

    L += ["## Top 10 oportunidades", "",
          "Ordenadas por cliques potenciais estimados em 90 dias. Podem se sobrepor (a mesma página aparece por consulta e por página): não some os números.", ""]
    if d["top10"]:
        for n, o in enumerate(d["top10"], 1):
            L += [f"{n}. **{o['tipo']}** (+{br(o['cliques_potenciais'])} cliques): {o['achado']} → causa provável: {o['causa']} → correção: {o['correcao']} → esforço: {o['esforco']}"]
        L += [""]
    else:
        L += ["Nenhuma oportunidade com ganho estimado nos dados disponíveis.", ""]

    L += ["## Limitações", "",
          "- Janela de 90 dias (e 28 contra 28 nas quedas e ascensões): sazonalidade e mudanças recentes distorcem.",
          "- Volume: poucas impressões deixam as taxas instáveis; por isso há mínimos de impressões e de cliques em cada análise.",
          "- Consultas anônimas ficam de fora das análises por consulta; a API também limita as linhas devolvidas.",
          "- A curva de CTR por posição é uma estimativa conservadora, baseada em estudos públicos de CTR; o CTR real depende da intenção, do dispositivo e da tela de resultados (AI Overview, mapa, anúncios). Use para ordenar, não como meta nem promessa.",
          "- Clique não é lead: cruze com o rastreamento de contatos antes de priorizar por receita."]
    for p in d.get("analises_puladas", []):
        L += [f"- Análise não feita: {p}."]
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------- CLI

def main(argv=None):
    utf8()
    ap = argparse.ArgumentParser(description="Oportunidades a partir do Search Console (JSON do gsc.py puxar ou CSVs da interface).")
    ap.add_argument("--gsc", help="JSON bruto do `gsc.py puxar`")
    ap.add_argument("--csv-consultas", help="Consultas.csv exportado da interface")
    ap.add_argument("--csv-paginas", help="Páginas.csv exportado da interface")
    ap.add_argument("--marca", help="termos de marca separados por vírgula")
    ap.add_argument("--pais", help="país esperado em código de 3 letras (ex.: bra)")
    ap.add_argument("--md", help="grava o relatório em markdown")
    ap.add_argument("--json", help="grava o JSON no contrato do Relatorio")
    a = ap.parse_args(argv)
    if not (a.gsc or a.csv_consultas or a.csv_paginas):
        ap.error("informe --gsc ou --csv-consultas/--csv-paginas")
    try:
        dados = carregar(a)
    except (OSError, ValueError) as e:
        print(f"Erro ao ler o insumo: {e}", file=sys.stderr)
        return 1
    rel = analisar(dados, a.marca, a.pais)
    for x in rel.achados:
        marca = {"ok": "OK   ", "falha": "FALHA", "aviso": "AVISO"}[x["estado"]]
        print(f"[{marca}] ({x['gravidade'][:4]}) {x['titulo']} · {x['evidencia'][:160]}")
    rel.imprimir_placar()
    if a.md:
        os.makedirs(os.path.dirname(os.path.abspath(a.md)), exist_ok=True)
        with open(a.md, "w", encoding="utf-8") as fh:
            fh.write(montar_md(rel))
        print(f"Salvo em {a.md}")
    if a.json:
        rel.silencioso = True
        rel.salvar(a.json)
        print(f"Salvo em {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
