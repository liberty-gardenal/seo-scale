#!/usr/bin/env python3
"""Protocolo de medição de GEO do SEO Scale (pilar geo). NÃO chama IA nenhuma.

O script organiza a medição manual descrita em references/geo.md: 5 perguntas fixas, 4 motores
(ChatGPT, Gemini, Perplexity e o resumo de IA do Google), 3 repetições por pergunta e motor em
cada rodada. Quem pergunta é uma pessoa; o script prepara o roteiro, guarda o registro e calcula.

Comandos:
  geo.py iniciar PASTA --marca "Nome" --servico "x" --cidade "y" [--perguntas arquivo.txt] [--forcar]
      cria PASTA/geo/perguntas.json e PASTA/geo/registro.csv (nunca sobrescreve sem --forcar)
  geo.py rodada PASTA [--data AAAA-MM-DD]
      imprime o roteiro (5 perguntas x 4 motores x 3 repetições = 60 linhas) e acrescenta ao
      registro.csv as linhas em branco da data (sem duplicar)
  geo.py resumo PASTA [--md SAIDA.md] [--json SAIDA.json]
      lê o registro: "aparece em X de 3" por data, motor e pergunta, taxa de presença geral e a
      comparação da última rodada com a primeira (tendência, nunca prova)

Preenchimento do registro.csv: `marca_aparece` com sim ou nao; linhas com essa coluna vazia contam
como não respondidas (rodada incompleta). Só Python 3, sem dependências.
"""
import argparse, csv, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comum import Relatorio, utf8, salvar_json, hoje  # noqa: E402

MOTORES = ["chatgpt", "gemini", "perplexity", "ai_overview"]
NOMES_MOTOR = {"chatgpt": "ChatGPT", "gemini": "Gemini", "perplexity": "Perplexity", "ai_overview": "AI Overview"}
REPETICOES = 3
CABECALHO = ["data", "pergunta_id", "pergunta", "motor", "repeticao", "marca_aparece", "posicao",
             "citou_junto", "pagina_citada", "print"]
# Modelos de references/geo.md (um por pergunta fixa).
MODELOS = [
    "Qual a melhor empresa de {servico} em {cidade}?",
    "Quem é {marca} e o que a {marca} faz?",
    "{marca} é confiável? Quais as avaliações?",
    "Quanto custa {servico} em {cidade}?",
    "Quem é especialista em {servico} no Brasil?",
]
N_PERGUNTAS = len(MODELOS)
SIM = {"sim", "s", "1", "true", "x", "yes", "y"}
NAO = {"nao", "não", "n", "0", "false", "no"}


class Erro(Exception):
    pass


def caminhos(pasta):
    base = os.path.join(pasta, "geo")
    return base, os.path.join(base, "perguntas.json"), os.path.join(base, "registro.csv")


def valida_data(d):
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", d or ""):
        raise Erro(f"Data inválida: {d!r} (use AAAA-MM-DD).")
    return d


def montar_perguntas(marca, servico, cidade, arquivo=None):
    if arquivo:
        with open(arquivo, encoding="utf-8-sig") as f:
            textos = [l.strip() for l in f if l.strip() and not l.lstrip().startswith("#")]
        if len(textos) != N_PERGUNTAS:
            raise Erro(f"{arquivo} tem {len(textos)} perguntas; o protocolo usa exatamente {N_PERGUNTAS}.")
    else:
        textos = [m.format(marca=marca, servico=servico, cidade=cidade) for m in MODELOS]
    return [{"id": f"P{i}", "texto": t} for i, t in enumerate(textos, 1)]


def cmd_iniciar(a):
    base, arq_p, arq_r = caminhos(a.pasta)
    os.makedirs(base, exist_ok=True)
    if os.path.exists(arq_p) and not a.forcar:
        print(f"Já existe {arq_p}: as perguntas são fixas e não são sobrescritas (use --forcar só se a linha de base for refeita).")
    else:
        perguntas = montar_perguntas(a.marca, a.servico, a.cidade, a.perguntas)
        salvar_json(arq_p, {"marca": a.marca, "servico": a.servico, "cidade": a.cidade, "criado_em": hoje(),
                            "motores": MOTORES, "repeticoes": REPETICOES, "perguntas": perguntas})
        print(f"Perguntas fixas gravadas em {arq_p}:")
        for p in perguntas:
            print(f"  {p['id']}: {p['texto']}")
        if a.forcar:
            print("Atenção: trocar as perguntas quebra a comparação com rodadas antigas.")
    if os.path.exists(arq_r):
        print(f"Registro mantido: {arq_r}")
    else:
        with open(arq_r, "w", encoding="utf-8", newline="") as f:
            csv.writer(f).writerow(CABECALHO)
        print(f"Registro criado: {arq_r}")
    return 0


def ler_perguntas(pasta):
    _, arq_p, _ = caminhos(pasta)
    if not os.path.exists(arq_p):
        raise Erro(f"Não achei {arq_p}. Rode primeiro: geo.py iniciar {pasta} --marca ... --servico ... --cidade ...")
    with open(arq_p, encoding="utf-8") as f:
        return json.load(f)


def ler_registro(pasta):
    _, _, arq_r = caminhos(pasta)
    if not os.path.exists(arq_r):
        raise Erro(f"Não achei {arq_r}. Rode primeiro: geo.py iniciar.")
    with open(arq_r, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def cmd_rodada(a):
    cfg = ler_perguntas(a.pasta)
    data = valida_data(a.data or hoje())
    _, _, arq_r = caminhos(a.pasta)
    linhas = ler_registro(a.pasta)
    existentes = {(l["data"], l["pergunta_id"], l["motor"], str(l["repeticao"])) for l in linhas}
    novas = []
    for p in cfg["perguntas"]:
        for m in cfg["motores"]:
            for r in range(1, cfg["repeticoes"] + 1):
                if (data, p["id"], m, str(r)) not in existentes:
                    novas.append({"data": data, "pergunta_id": p["id"], "pergunta": p["texto"], "motor": m,
                                  "repeticao": r, "marca_aparece": "", "posicao": "", "citou_junto": "",
                                  "pagina_citada": "", "print": ""})
    if novas:
        with open(arq_r, "a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=CABECALHO)
            for n in novas:
                w.writerow(n)
    total = len(cfg["perguntas"]) * len(cfg["motores"]) * cfg["repeticoes"]
    print(f"Rodada de {data} · {len(cfg['perguntas'])} perguntas x {len(cfg['motores'])} motores x {cfg['repeticoes']} repetições = {total} linhas")
    print("Roteiro: abra cada motor em janela anônima ou sem histórico, faça a pergunta exatamente como está, "
          "repita 3 vezes (nova conversa a cada uma), anote e guarde o print.")
    for p in cfg["perguntas"]:
        print(f"\n{p['id']}: {p['texto']}")
        print("  motores: " + ", ".join(NOMES_MOTOR.get(m, m) for m in cfg["motores"]) + f" · {cfg['repeticoes']} repetições cada")
    print("\nPreencha em registro.csv: marca_aparece (sim/nao), posicao, citou_junto, pagina_citada, print.")
    print(f"{len(novas)} linhas em branco acrescentadas ({total - len(novas)} já existiam) em {arq_r}")
    return 0


def aparece(v):
    v = (v or "").strip().lower()
    if v in SIM:
        return True
    if v in NAO:
        return False
    return None


def calcular(linhas, cfg=None):
    """Agrega o registro por data, motor e pergunta. Devolve dict serializável."""
    esperado_por_rodada = None
    if cfg:
        esperado_por_rodada = len(cfg["perguntas"]) * len(cfg["motores"]) * cfg["repeticoes"]
    esperado_por_rodada = esperado_por_rodada or N_PERGUNTAS * len(MOTORES) * REPETICOES
    reps = (cfg or {}).get("repeticoes", REPETICOES)
    rodadas = {}
    for l in linhas:
        d = rodadas.setdefault(l["data"], {"linhas": 0, "respondidas": 0, "aparece": 0, "motores": {}, "perguntas": {}})
        d["linhas"] += 1
        v = aparece(l.get("marca_aparece"))
        cel = d["motores"].setdefault(l["motor"], {})
        c = cel.setdefault(l["pergunta_id"], {"respondidas": 0, "aparece": 0})
        if v is not None:
            d["respondidas"] += 1
            c["respondidas"] += 1
            if v:
                d["aparece"] += 1
                c["aparece"] += 1
        d["perguntas"][l["pergunta_id"]] = l.get("pergunta", "")
    for d in rodadas.values():
        d["esperado"] = esperado_por_rodada
        d["completa"] = d["respondidas"] >= esperado_por_rodada
        d["taxa"] = round(d["aparece"] / d["respondidas"], 4) if d["respondidas"] else None
        por_motor = {}
        for m, perg in d["motores"].items():
            r = sum(c["respondidas"] for c in perg.values())
            s = sum(c["aparece"] for c in perg.values())
            por_motor[m] = {"respondidas": r, "aparece": s, "taxa": round(s / r, 4) if r else None}
        d["por_motor"] = por_motor
    datas = sorted(rodadas)
    com_dados = [x for x in datas if rodadas[x]["respondidas"]]
    tend = None
    if len(com_dados) >= 2:
        p, u = rodadas[com_dados[0]], rodadas[com_dados[-1]]
        tend = {"primeira": com_dados[0], "ultima": com_dados[-1], "taxa_primeira": p["taxa"], "taxa_ultima": u["taxa"],
                "diferenca_pontos": round((u["taxa"] - p["taxa"]) * 100, 1)}
    return {"repeticoes": reps, "esperado_por_rodada": esperado_por_rodada, "datas": datas, "rodadas": rodadas, "tendencia": tend}


def pc(x):
    return "—" if x is None else f"{x * 100:.0f}%".replace(".", ",")


def montar_md(res, marca):
    reps = res["repeticoes"]
    L = [f"# Medição de GEO · {marca}", "",
         f"Protocolo de perguntas fixas: cada pergunta é feita {reps} vezes por motor em cada rodada; "
         "a marca \"aparece em X de {0}\" conta quantas respostas a citaram. As respostas das IAs variam de uma execução para outra.".format(reps), "",
         "## Presença por rodada", "", "| Data | Respondidas | Aparece | Taxa de presença | Situação |", "|---|---|---|---|---|"]
    for d in res["datas"]:
        r = res["rodadas"][d]
        L.append(f"| {d} | {r['respondidas']} de {r['esperado']} | {r['aparece']} | {pc(r['taxa'])} | {'completa' if r['completa'] else 'incompleta'} |")
    for d in res["datas"]:
        r = res["rodadas"][d]
        if not r["respondidas"]:
            continue
        L += ["", f"## Rodada {d}: aparece em X de {reps}", ""]
        motores = [m for m in MOTORES if m in r["motores"]] + [m for m in r["motores"] if m not in MOTORES]
        L += ["| Pergunta | " + " | ".join(NOMES_MOTOR.get(m, m) for m in motores) + " |", "|---|" + "---|" * len(motores)]
        for pid in sorted(r["perguntas"]):
            cels = []
            for m in motores:
                c = r["motores"][m].get(pid)
                cels.append("—" if not c or not c["respondidas"] else f"{c['aparece']} de {c['respondidas']}")
            L.append(f"| {pid}: {r['perguntas'][pid]} | " + " | ".join(cels) + " |")
        L += ["", "| Motor | Aparece | Respondidas | Taxa |", "|---|---|---|---|"]
        L += [f"| {NOMES_MOTOR.get(m, m)} | {r['por_motor'][m]['aparece']} | {r['por_motor'][m]['respondidas']} | {pc(r['por_motor'][m]['taxa'])} |" for m in motores]
    L += ["", "## Tendência", ""]
    t = res["tendencia"]
    if t:
        L += [f"Primeira rodada ({t['primeira']}): {pc(t['taxa_primeira'])} de presença. Última ({t['ultima']}): {pc(t['taxa_ultima'])}. "
              f"Diferença: {str(t['diferenca_pontos']).replace('.', ',')} pontos percentuais."]
    else:
        L += ["Só há uma rodada com respostas: esta é a linha de base. A comparação começa na próxima."]
    L += ["", "**Tendência, nunca prova.** São poucas perguntas e as IAs variam entre execuções; use a diferença para conversar, "
              "nunca como número exato em promessa ou case. Frase certa: medimos todo mês as mesmas perguntas e mostramos o antes e o depois.", ""]
    return "\n".join(L)


def analisar(res, marca):
    rel = Relatorio("geo", marca, silencioso=True)
    rel.dados = res
    datas = res["datas"]
    com_dados = [d for d in datas if res["rodadas"][d]["respondidas"]]
    if com_dados:
        ult = res["rodadas"][com_dados[-1]]
        rel.add("GEO_PRESENCA", "geo", "info", True, "Presença geral nas respostas de IA",
                f"{pc(ult['taxa'])} em {com_dados[-1]} ({ult['aparece']} de {ult['respondidas']} respostas). Tendência, não prova.")
        if ult["taxa"] == 0:
            rel.add("GEO_PRESENCA_ZERO", "geo", "importante", False, "A marca não aparece em nenhuma resposta (linha de base)",
                    f"0 de {ult['respondidas']} respostas em {com_dados[-1]}. Informativo de linha de base: é o ponto de partida do antes e depois.",
                    correcao="Entidade consistente, páginas citáveis (resposta direta, tabela, schema) e menções de fora; ver references/geo.md.",
                    esforco="alto", aviso=True)
    t = res["tendencia"]
    if t and t["taxa_ultima"] < t["taxa_primeira"]:
        rel.add("GEO_QUEDA", "geo", "importante", False, "Presença caiu entre a primeira e a última rodada",
                f"{pc(t['taxa_primeira'])} ({t['primeira']}) para {pc(t['taxa_ultima'])} ({t['ultima']}). Pode ser variação normal das IAs; confirme na próxima rodada.",
                correcao="Rever as páginas citadas antes, mudanças recentes no site e a consistência da entidade.", esforco="medio", aviso=True)
    incompletas = [d for d in datas if not res["rodadas"][d]["completa"]]
    if incompletas:
        rel.add("GEO_RODADA_INCOMPLETA", "geo", "menor", False, "Rodada incompleta",
                "; ".join(f"{d}: {res['rodadas'][d]['respondidas']} de {res['rodadas'][d]['esperado']} respondidas" for d in incompletas),
                correcao="Preencher marca_aparece (sim/nao) em todas as linhas da rodada antes de comparar.", esforco="baixo", aviso=True)
    return rel


def cmd_resumo(a):
    linhas = ler_registro(a.pasta)
    if not linhas:
        raise Erro("O registro.csv está vazio: rode `geo.py rodada` e preencha.")
    try:
        cfg = ler_perguntas(a.pasta)
    except Erro:
        cfg = None
    marca = (cfg or {}).get("marca", os.path.basename(os.path.abspath(a.pasta)))
    res = calcular(linhas, cfg)
    rel = analisar(res, marca)
    for x in rel.achados:
        etiqueta = {"ok": "OK   ", "falha": "FALHA", "aviso": "AVISO"}[x["estado"]]
        print(f"[{etiqueta}] ({x['gravidade'][:4]}) {x['titulo']} · {x['evidencia'][:160]}")
    if a.md:
        os.makedirs(os.path.dirname(os.path.abspath(a.md)), exist_ok=True)
        with open(a.md, "w", encoding="utf-8") as f:
            f.write(montar_md(res, marca))
        print(f"Salvo em {a.md}")
    if a.json:
        rel.salvar(a.json)
        print(f"Salvo em {a.json}")
    return 0


def main(argv=None):
    utf8()
    ap = argparse.ArgumentParser(description="Protocolo de medição de GEO (não chama IA nenhuma).")
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("iniciar"); p.add_argument("pasta")
    p.add_argument("--marca", required=True); p.add_argument("--servico", required=True); p.add_argument("--cidade", required=True)
    p.add_argument("--perguntas", help="arquivo .txt com 5 perguntas (uma por linha) no lugar dos modelos")
    p.add_argument("--forcar", action="store_true", help="sobrescreve perguntas.json (quebra a comparação)")
    p = sp.add_parser("rodada"); p.add_argument("pasta"); p.add_argument("--data")
    p = sp.add_parser("resumo"); p.add_argument("pasta"); p.add_argument("--md"); p.add_argument("--json")
    a = ap.parse_args(argv)
    try:
        return {"iniciar": cmd_iniciar, "rodada": cmd_rodada, "resumo": cmd_resumo}[a.cmd](a)
    except Erro as e:
        print(str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
