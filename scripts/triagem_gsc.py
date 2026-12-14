#!/usr/bin/env python3
"""Triagem da carteira no Search Console (modo 5).

Entrada: CSV com colunas propriedade,cliques,impressoes,posicao, 3 meses.
Aceita números no formato do Search Console ("275 mil", "1.110", "8,9").
Uso: python triagem_gsc.py carteira.csv [--ctr-alvo 0.02] [--md saida.md]
Classifica cada propriedade e estima o ganho de cliques se a CTR chegar ao alvo.
"""
import argparse, csv, sys

ORDEM = ["Quebrada", "CTR crítica", "Posição ótima, CTR baixa", "Zona de ataque",
         "Pouca demanda", "Sem presença", "Saudável", "Na média"]
ACAO = {
    "Quebrada": "Diagnóstico técnico (Páginas e Indexação) antes de qualquer texto",
    "CTR crítica": "Reescrever título e descrição das 10 páginas de maior impressão (efeito em 2 a 4 semanas)",
    "Posição ótima, CTR baixa": "Reescrita de título e descrição, custo quase zero (2 a 4 semanas)",
    "Zona de ataque": "Conteúdo e link interno nos termos comerciais (2 a 4 meses)",
    "Pouca demanda": "Conteúdo que gere impressão antes de otimizar",
    "Sem presença": "Conversar com o cliente: o canal dele não é busca orgânica agora",
    "Saudável": "Não mexer; usar os títulos como modelo",
    "Na média": "Acompanhar",
}
COM_GANHO = ("Quebrada", "CTR crítica", "Posição ótima, CTR baixa")


def num(v):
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


def n0(x):
    return format(round(x), ",").replace(",", ".")


def pc(x):
    return f"{x:.1%}".replace(".", ",")


def d1(x):
    return f"{x:.1f}".replace(".", ",")


def classe(i, p, ctr):
    if i < 500:
        return "Sem presença"
    if p >= 25 or (ctr < 0.005 and p >= 15 and i >= 5000):
        return "Quebrada"
    if ctr < 0.01 and i > 50000:
        return "CTR crítica"
    if 11 <= p <= 20:
        return "Zona de ataque" if i >= 3000 else "Pouca demanda"
    if p <= 5.5 and ctr < 0.05:
        return "Posição ótima, CTR baixa"
    if ctr >= 0.04:
        return "Saudável"
    return "Na média"


def main():
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("--ctr-alvo", type=float, default=0.02)
    ap.add_argument("--md")
    a = ap.parse_args()

    linhas = []
    with open(a.csv, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            r = {k.strip().lower(): v for k, v in r.items()}
            c = num(r.get("cliques"))
            i = num(r.get("impressoes") or r.get("impressões"))
            p = num(r.get("posicao") or r.get("posição"))
            if None in (c, i, p) or not i:
                continue
            ctr = c / i
            g = classe(i, p, ctr)
            ganho = max(0, round(i * a.ctr_alvo - c)) if g in COM_GANHO else 0
            linhas.append((r.get("propriedade"), c, i, ctr, p, g, ganho))

    tot_c = sum(l[1] for l in linhas)
    tot_i = sum(l[2] for l in linhas)
    out = ["# Triagem da carteira", "",
           f"{len(linhas)} propriedades · {n0(tot_i)} impressões · {n0(tot_c)} cliques · CTR {pc(tot_c / tot_i if tot_i else 0)}"]
    for g in ORDEM:
        grupo = sorted([l for l in linhas if l[5] == g], key=lambda l: -l[2])
        if not grupo:
            continue
        out += ["", f"## {g} ({len(grupo)})", "", f"Ação: {ACAO[g]}", "",
                f"| Propriedade | Cliques | Impressões | CTR | Posição | Ganho se CTR = {pc(a.ctr_alvo)} |",
                "|---|---|---|---|---|---|"]
        for prop, c, i, ctr, pos, _, ganho in grupo:
            out.append(f"| {prop} | {n0(c)} | {n0(i)} | {pc(ctr)} | {d1(pos)} | {('+' + n0(ganho)) if ganho else '—'} |")
    ganho_total = sum(l[6] for l in linhas)
    out += ["", f"Ganho estimado nos grupos de CTR: +{n0(ganho_total)} cliques no período, sem ganhar posição. "
                "É estimativa, e clique não é lead: cruze com o rastreamento de contatos antes de priorizar por receita."]
    txt = "\n".join(out)
    print(txt)
    if a.md:
        with open(a.md, "w", encoding="utf-8") as fh:
            fh.write(txt)
        print(f"\nSalvo em {a.md}")


if __name__ == "__main__":
    main()
