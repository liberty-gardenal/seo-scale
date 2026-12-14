#!/usr/bin/env python3
"""Estado do projeto SEO/GEO de um cliente (modo loop).

A pasta do projeto guarda: plano.json (tarefas e estado), estrutura.md (o entregável
de 24 horas), diario.md (o que cada volta do loop fez) e medicoes/.

Comandos:
  init PASTA --cliente NOME --dominio DOMINIO --tipo ajustes|novo [--spa] [--sem-local] [--marca a,b] [--sem-gsc] [--confirmar]
                                 já roda o passo 0 (gsc.py inicio): puxa o Search Console; sem propriedade, só
                                 mostra o que criaria (com --confirmar, cria de verdade)
  proxima PASTA                  próxima tarefa que pode ser feita agora
  marcar PASTA ID STATUS [--evidencia TEXTO]   STATUS: pendente|andando|feito|bloqueado|pulado
  aprovar PASTA ID --por NOME     libera um portão (publicar, entregar ao cliente)
  adicionar PASTA --id ID --pilar R|W|O|G|P|M|S --titulo T --pronto CRITERIO [--deps A,B] [--portao] [--fase F]
  resumo PASTA
  gsc PASTA [--marca a,b] [--confirmar]   roda o passo 0 de novo (depois do gsc.py auth ou do TXT no DNS)
"""
import argparse, json, os, subprocess, sys, time, shutil

AQUI = os.path.dirname(os.path.abspath(__file__))
TEMPLATES = os.path.join(AQUI, "..", "templates")

def hoje():
    return time.strftime("%Y-%m-%d %H:%M")

def T(id, fase, pilar, titulo, pronto, deps=(), portao=False, dono="", so=None):
    return {"id": id, "fase": fase, "pilar": pilar, "titulo": titulo, "pronto": pronto,
            "deps": list(deps), "portao": portao, "aprovado_por": None, "dono": dono,
            "status": "pendente", "evidencia": [], "_so": so}

def catalogo():
    return [
        # PASSO 0: Search Console, antes de tudo (gsc.py inicio roda sozinho no init)
        T("SC0", "mapear", "M", "Search Console: acessar a propriedade do cliente ou criar uma",
          "gsc.py inicio rodou: ACESSO com medicoes/gsc-resumo.md, ou propriedade criada e medicoes/gsc-verificacao.json com o TXT"),
        T("SC1", "executar", "R", "Verificar a posse: TXT de medicoes/gsc-verificacao.json no DNS do cliente",
          "gsc.py verificar retorna VERIFICADA e os dados foram puxados", ["SC0"], portao=True, dono="quem tem o DNS (TI ou o cliente)"),
        # MAPEAR: as oito partes da Estrutura de 24 horas
        T("M0", "mapear", "M", "Acessos e informações do onboarding conferidos",
          "Lista de acessos marcada item a item (domínio, Search Console, GA4, GTM, Perfil do Google, contas de anúncio, WhatsApp); o que falta vira pedido ao cliente"),
        T("M0A", "mapear", "M", "Fonte do código: onde está o código-fonte do site e quem publica",
          "Repositório/pasta/CMS identificado e acessado; sem a fonte, só se aplica o que vive no servidor (.htaccess, robots.txt, sitemap.xml, cabeçalhos) e os textos vão como lista para quem tem a fonte", ["M0"]),
        T("M0B", "mapear", "M", "Medição de lead orgânico: eventos-chave no GA4 conferidos antes de prometer qualquer coisa",
          "GA4 lista generate_lead/whatsapp_click como evento-chave e o orgânico mostra contagem; se não, vira tarefa R2 e a promessa de lead espera", ["M0"]),
        # PILAR G COMEÇA NO DIA 1 (não é o último): Perfil do Google, avaliações e NAP
        T("G1", "mapear", "G", "Dia 1 · Perfil do Google: avaliar o que existe e abrir as pendências (categoria, descrição, telefone, fotos, verificação)",
          "Checklist de local-e-autoridade.md preenchido com o estado atual; o que depende do cliente ou do painel do Google virou instrução com dono", ["M0"], so="local"),
        T("G2", "mapear", "G", "Dia 1 · NAP igual no site, no Perfil, nas redes e nos diretórios; pedido de avaliações iniciado",
          "Planilha de NAP sem divergência (ou divergências listadas); mensagem de pedido de avaliação entregue ao cliente para enviar a clientes reais", ["G1"], so="local"),
        T("M1", "mapear", "M", "Buscas do mercado: 10 a 20 termos de fundo de funil",
          "Tabela termo | intenção | volume (fonte ou 'estimativa') | página dona", ["M0"]),
        T("M2", "mapear", "M", "Quem aparece primeiro nos 5 termos principais",
          "Top 3 do Google, top 3 do mapa e anúncios por termo, com print datado em medicoes/", ["M1"]),
        T("M3", "mapear", "O", "Linha de base das IAs: 5 perguntas fixas",
          "perguntas fixas × ChatGPT, Gemini, Perplexity e AI Overview (3 repetições por mecanismo) na planilha de geo.md, mais o dado de IA do Search Console", ["M1"]),
        T("M4", "mapear", "R", "O que já existe: sonda antes, Search Console, Perfil do Google, anúncios",
          "medicoes/sonda-antes.json salvo; medicoes/gsc-resumo.md lido (ou 'propriedade nova, sem dados'); Perfil do Google avaliado", ["M0", "SC0"]),
        T("M5", "mapear", "M", "Decisão: site novo ou ajustes, com o motivo",
          "Critérios do modo 2 respondidos com evidência da M4", ["M4"]),
        T("M6", "mapear", "W", "Páginas que vão ao ar no dia 7 (no máximo 5 de serviço)",
          "Uma linha por página: endereço | busca principal | o que responde; cada página vira tarefa W1.x", ["M1", "M5"]),
        T("M7", "mapear", "M", "De onde vem o lead do 1º mês, por fonte",
          "Previsão honesta por fonte (base, anúncio, mapa, orgânico, IA)", ["M2", "M4"]),
        T("M8", "mapear", "M", "O que o cliente precisa fazer e até quando",
          "Aprovações, fotos, avaliações, verba de anúncio e hospedagem, cada item com data", ["M5"]),
        T("M9", "mapear", "M", "Entregar a Estrutura (estrutura.md) ao cliente",
          "estrutura.md completa, sem campo vazio, revisada pelas regras de promessas.md", ["M0A", "M0B", "M1", "M2", "M3", "M4", "M5", "M6", "M7", "M8"], portao=True, dono="responsável pelo projeto"),
        # EXECUTAR · R
        T("R2", "executar", "R", "GA4 + GTM com whatsapp_click e generate_lead", "Os dois eventos aparecem no DebugView", ["M9"]),
        T("R3", "executar", "R", "Host único: variantes em um 301", "Sonda: todas as variantes OK", ["M9"]),
        T("R4", "executar", "R", "Canonical com host fixo em todas as páginas", "Sonda: canonical OK na home e nas internas", ["M9"]),
        T("R5", "executar", "R", "404 real para URL inventada", "Sonda: 404 OK", ["M9"]),
        T("R6", "executar", "R", "HTML próprio por página (prerender/SSR)", "Sonda: páginas internas com título e canonical próprios", ["M9"], so="spa"),
        T("R7", "executar", "R", "Robôs de IA liberados no robots.txt E no servidor/CDN", "Sonda: GPTBot, ClaudeBot, PerplexityBot e OAI-SearchBot abrem com 200", ["M9"]),
        T("R8", "executar", "R", "Sitemap gerado no build e enviado no Search Console", "Sonda: sitemap XML OK; gsc.py sitemap mostra o envio sem erro", ["SC1"]),
        T("R9", "executar", "R", "Schema: Organization/LocalBusiness com @id, Service, FAQPage, BreadcrumbList", "Sonda: JSON-LD com @id; validador sem erro", ["M9"]),
        T("R10", "executar", "R", "llms.txt na raiz (opcional, informativo: sem evidência de que as IAs o usem)", "Se for feito, a sonda mostra existe; não entra na nota", ["M9"]),
        T("R11", "executar", "R", "301 de toda página antiga que tinha impressão", "Lista do GSC × mapa de redirects, 0 página com impressão sem destino", ["M9"], so="novo"),
        # EXECUTAR · W
        T("W1", "executar", "W", "Páginas do dia 7 escritas (uma tarefa W1.x por página da M6)", "Todas as W1.x feitas", ["M6", "M9"]),
        T("W2", "executar", "W", "Títulos e descrições das páginas com impressão", "Títulos ≤65, descrição 70–165, termo + diferencial + cidade", ["M9"]),
        T("W3", "executar", "W", "Reescrita das páginas nas posições 8 a 20", "Lista do GSC atacada; antes/depois registrado", ["M9"], so="ajustes"),
        T("W4", "executar", "W", "LCP no celular medido e corrigido", "LCP antes e depois anotados", ["M9"]),
        # EXECUTAR · O e G
        T("O1", "executar", "O", "Entidade consistente: nome, descrição curta, NAP, bio igual em todo lugar", "Site, Perfil do Google, redes e llms.txt conferidos", ["M9"]),
        T("O2", "executar", "O", "Resposta direta de 40–60 palavras após H2 em pergunta nas páginas do dia 7", "Todas as W1.x com resposta direta e FAQ no HTML", ["W1"]),
        T("G3", "executar", "G", "Perfil do Google completo e verificado (feito pelo responsável no painel, com a instrução da G1)", "Checklist de local-e-autoridade.md completo; verificação concluída", ["M9"], so="local"),
        T("G4", "executar", "G", "Pedido de avaliações enviado a 10 clientes reais da base; responder toda avaliação", "Mensagem enviada pelo cliente; data anotada", ["G2"], so="local"),
        # DIA 7 · publicar
        T("P1", "executar", "P", "Publicar", "Tudo de R, W1 e O2 feito; aprovação 'pode subir' do dono",
          ["R3", "R4", "R5", "R7", "R9", "W1", "O2"], portao=True, dono="responsável pelo projeto"),
        T("P2", "executar", "P", "Conferir no ar + sonda depois", "medicoes/sonda-depois.json com placar maior que o de antes", ["P1"]),
        T("P3", "executar", "P", "Indexação pedida (≈10 URLs por dia)", "Home e páginas de serviço pedidas no GSC", ["P1", "R8"]),
        T("P4", "executar", "P", "Anúncios no ar (se houver verba do cliente)", "Campanha ativa apontando para as páginas novas", ["P1"]),
        T("P5", "executar", "P", "Mensagem ao cliente com o link de cada página", "Mensagem enviada", ["P2"]),
        # MEDIR
        T("S2", "medir", "S", "Semana 2: o que indexou, corrigir o que ficou de fora", "Cobertura do GSC anotada", ["P3"]),
        T("S3", "medir", "S", "Semana 3: 2 a 4 conteúdos de fundo de funil; responder avaliações", "Conteúdos publicados com aprovação", ["S2"]),
        T("S4", "medir", "S", "Semana 4: as perguntas fixas às IAs (3 repetições por mecanismo) e as posições da Estrutura", "Planilha GEO e posições atualizadas; resultado lido como tendência, não prova", ["S3"]),
        T("S30", "medir", "S", "Relatório do dia 30 (templates/relatorio-30-dias.md)", "Relatório entregue ao cliente", ["S4"], portao=True, dono="responsável pelo projeto"),
    ]

def caminho(pasta, nome):
    return os.path.join(pasta, nome)

def carregar(pasta):
    with open(caminho(pasta, "plano.json"), encoding="utf-8") as f:
        return json.load(f)

def salvar(pasta, plano):
    plano["atualizado"] = hoje()
    with open(caminho(pasta, "plano.json"), "w", encoding="utf-8") as f:
        json.dump(plano, f, ensure_ascii=False, indent=2)

def diario(pasta, linha):
    with open(caminho(pasta, "diario.md"), "a", encoding="utf-8") as f:
        f.write(f"- {hoje()} · {linha}\n")

def fase_atual(plano):
    ts = plano["tarefas"]
    for fase in ("mapear", "executar", "medir"):
        pend = [t for t in ts if t["fase"] == fase and t["status"] not in ("feito", "pulado")]
        if pend:
            return fase
    return "concluido"

def cmd_init(a):
    os.makedirs(a.pasta, exist_ok=True)
    os.makedirs(caminho(a.pasta, "medicoes"), exist_ok=True)
    if os.path.exists(caminho(a.pasta, "plano.json")):
        sys.exit("plano.json já existe nesta pasta; use 'resumo' ou 'proxima'.")
    flags = {"spa": a.spa, "novo": a.tipo == "novo", "ajustes": a.tipo == "ajustes", "local": not a.sem_local}
    tarefas = []
    for t in catalogo():
        so = t.pop("_so")
        if so and not flags.get(so):
            continue
        tarefas.append(t)
    ids = {t["id"] for t in tarefas}
    for t in tarefas:
        t["deps"] = [d for d in t["deps"] if d in ids]
    plano = {"cliente": a.cliente, "dominio": a.dominio, "tipo": a.tipo, "spa": a.spa,
             "local": flags["local"], "criado": hoje(), "tarefas": tarefas}
    salvar(a.pasta, plano)
    modelo = os.path.join(TEMPLATES, "estrutura-24h.md")
    destino = caminho(a.pasta, "estrutura.md")
    if os.path.exists(modelo) and not os.path.exists(destino):
        txt = open(modelo, encoding="utf-8").read().replace("{{CLIENTE}}", a.cliente).replace("{{DOMINIO}}", a.dominio).replace("{{DATA}}", time.strftime("%d/%m/%Y"))
        open(destino, "w", encoding="utf-8").write(txt)
    open(caminho(a.pasta, "diario.md"), "a", encoding="utf-8").write(f"# Diário · {a.cliente}\n\n")
    diario(a.pasta, f"Projeto criado: {a.cliente} ({a.dominio}), tipo {a.tipo}{', SPA' if a.spa else ''}, {len(tarefas)} tarefas")
    print(f"Projeto criado em {a.pasta} com {len(tarefas)} tarefas.")
    if not a.sem_gsc:
        passo_zero(a.pasta, a.dominio, a.marca, a.confirmar)
    print(f"Próximo passo: estado.py proxima {a.pasta}")

def passo_zero(pasta, dominio, marca=None, confirmar=False):
    """Roda gsc.py inicio e registra o resultado em SC0/SC1."""
    cmd = [sys.executable, os.path.join(AQUI, "gsc.py"), "inicio", dominio, "--pasta", pasta]
    if marca:
        cmd += ["--marca", marca]
    if confirmar:
        cmd += ["--confirmar"]
    print("\n--- Passo 0 · Search Console ---")
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    saida = (r.stdout + r.stderr).strip()
    print(saida)
    plano = carregar(pasta); por_id = {t["id"]: t for t in plano["tarefas"]}
    chaves = ("ACESSO", "AUSENTE", "CRIADA", "AGUARDANDO", "SEM_")
    primeira = next((l for l in saida.splitlines() if l.startswith(chaves)), saida.splitlines()[-1] if saida else "")
    def ev(t, txt):
        t["evidencia"].append({"quando": hoje(), "texto": txt})
    if r.returncode == 0:
        por_id["SC0"]["status"] = "feito"; ev(por_id["SC0"], primeira)
        por_id["SC1"]["status"] = "pulado"; ev(por_id["SC1"], "A conta autorizada já tem acesso")
    elif r.returncode == 3:
        por_id["SC0"]["status"] = "feito"; ev(por_id["SC0"], primeira)
        ev(por_id["SC1"], "TXT em medicoes/gsc-verificacao.json aguardando quem tem o DNS")
    else:
        por_id["SC0"]["status"] = "bloqueado"; ev(por_id["SC0"], saida.splitlines()[-1] if saida else "gsc.py falhou")
    salvar(pasta, plano)
    diario(pasta, f"Passo 0 (Search Console): código {r.returncode} · {primeira}")

def pronta(t, por_id):
    return t["status"] == "pendente" and all(por_id[d]["status"] in ("feito", "pulado") for d in t["deps"] if d in por_id)

def cmd_proxima(a):
    plano = carregar(a.pasta)
    ts = plano["tarefas"]; por_id = {t["id"]: t for t in ts}
    fase = fase_atual(plano)
    if fase == "concluido":
        print("CONCLUIDO: todas as tarefas feitas. Gere o relatório final e registre o caso em seo/06-caso.md (no projeto, não na skill)."); return
    sc0 = por_id.get("SC0")
    if sc0 and sc0["status"] in ("pendente", "bloqueado"):
        motivo = sc0["evidencia"][-1]["texto"] if sc0["evidencia"] else "ainda não rodou"
        print(f"ATENCAO SC0: Search Console sem acesso ({motivo})."
              f"\n  Resolva primeiro: as variáveis SEO_GOOGLE_* (leitura) ou gsc.py auth (escritas) e depois estado.py gsc {a.pasta}. As tarefas que precisam dos dados esperam.\n")
    andando = [t for t in ts if t["status"] == "andando"]
    if andando:
        t = andando[0]
        print(f"CONTINUAR {t['id']} [{t['pilar']}] {t['titulo']}\n  Pronto quando: {t['pronto']}"); return
    candidatas = [t for t in ts if pronta(t, por_id)]
    for t in candidatas:
        if t["portao"] and not t["aprovado_por"]:
            continue
        print(f"FAZER {t['id']} [{t['pilar']}] fase {t['fase']}: {t['titulo']}\n  Pronto quando: {t['pronto']}" + (f"\n  Dono: {t['dono']}" if t['dono'] else ""))
        return
    portoes = [t for t in candidatas if t["portao"] and not t["aprovado_por"]]
    if portoes:
        t = portoes[0]
        print(f"PORTAO {t['id']}: {t['titulo']}\n  Precisa de aprovação humana ({t['dono'] or 'responsável'}). Pare o loop, mostre o que está pronto e peça: estado.py aprovar {a.pasta} {t['id']} --por NOME"); return
    bloq = [t for t in ts if t["status"] == "bloqueado"]
    if bloq:
        print("BLOQUEADO: nada pode andar até resolver:\n" + "\n".join(f"  {t['id']} {t['titulo']} — {t['evidencia'][-1]['texto'] if t['evidencia'] else ''}" for t in bloq)); return
    print("ESPERANDO: tarefas dependem de algo fora do plano. Rode 'resumo'.")

def cmd_gsc(a):
    plano = carregar(a.pasta)
    passo_zero(a.pasta, plano["dominio"], a.marca, a.confirmar)

def cmd_marcar(a):
    plano = carregar(a.pasta); por_id = {t["id"]: t for t in plano["tarefas"]}
    if a.id not in por_id: sys.exit(f"Tarefa {a.id} não existe.")
    t = por_id[a.id]
    if a.status == "feito" and t["portao"] and not t["aprovado_por"]:
        sys.exit(f"{a.id} é portão: precisa de 'aprovar' antes de 'feito'.")
    t["status"] = a.status
    if a.evidencia:
        t["evidencia"].append({"quando": hoje(), "texto": a.evidencia})
    salvar(a.pasta, plano)
    diario(a.pasta, f"{a.id} → {a.status}" + (f": {a.evidencia}" if a.evidencia else ""))
    print(f"{a.id} marcada como {a.status}. Fase atual: {fase_atual(plano)}")

def cmd_aprovar(a):
    plano = carregar(a.pasta); por_id = {t["id"]: t for t in plano["tarefas"]}
    t = por_id.get(a.id) or sys.exit(f"Tarefa {a.id} não existe.")
    t["aprovado_por"] = {"nome": a.por, "quando": hoje()}
    salvar(a.pasta, plano)
    diario(a.pasta, f"Portão {a.id} aprovado por {a.por}")
    print(f"{a.id} aprovada por {a.por}.")

def cmd_adicionar(a):
    plano = carregar(a.pasta)
    if any(t["id"] == a.id for t in plano["tarefas"]): sys.exit(f"{a.id} já existe.")
    t = T(a.id, a.fase, a.pilar, a.titulo, a.pronto, [d for d in (a.deps or "").split(",") if d], a.portao)
    t.pop("_so")
    plano["tarefas"].append(t)
    # tarefa-mãe (ex.: W1) passa a depender das filhas (W1.1, W1.2...)
    mae = a.id.split(".")[0]
    for m in plano["tarefas"]:
        if m["id"] == mae and mae != a.id and a.id not in m["deps"]:
            m["deps"].append(a.id)
    salvar(a.pasta, plano)
    diario(a.pasta, f"Tarefa adicionada: {a.id} {a.titulo}")
    print(f"{a.id} adicionada.")

def cmd_resumo(a):
    plano = carregar(a.pasta); ts = plano["tarefas"]
    print(f"{plano['cliente']} · {plano['dominio']} · tipo {plano['tipo']} · fase {fase_atual(plano)} · atualizado {plano.get('atualizado')}")
    for fase in ("mapear", "executar", "medir"):
        f = [t for t in ts if t["fase"] == fase]
        if not f: continue
        feitas = sum(t["status"] in ("feito", "pulado") for t in f)
        print(f"\n{fase.upper()} {feitas}/{len(f)}")
        for t in f:
            marca = {"feito": "x", "pulado": "-", "andando": ">", "bloqueado": "!", "pendente": " "}[t["status"]]
            extra = " (portão" + (f", aprovado por {t['aprovado_por']['nome']}" if t["aprovado_por"] else ", aguardando") + ")" if t["portao"] else ""
            print(f"  [{marca}] {t['id']:5} {t['pilar']} {t['titulo']}{extra}")

def main():
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("init"); p.add_argument("pasta"); p.add_argument("--cliente", required=True); p.add_argument("--dominio", required=True)
    p.add_argument("--tipo", choices=["ajustes", "novo"], required=True); p.add_argument("--spa", action="store_true"); p.add_argument("--sem-local", action="store_true")
    p.add_argument("--marca", help="termos de marca separados por vírgula, para separar busca de marca"); p.add_argument("--sem-gsc", action="store_true", help="pular o passo 0 (só para teste)")
    p.add_argument("--confirmar", action="store_true", help="permite ao passo 0 criar a propriedade no Search Console")
    p = sp.add_parser("proxima"); p.add_argument("pasta")
    p = sp.add_parser("marcar"); p.add_argument("pasta"); p.add_argument("id"); p.add_argument("status", choices=["pendente", "andando", "feito", "bloqueado", "pulado"]); p.add_argument("--evidencia")
    p = sp.add_parser("aprovar"); p.add_argument("pasta"); p.add_argument("id"); p.add_argument("--por", required=True)
    p = sp.add_parser("adicionar"); p.add_argument("pasta"); p.add_argument("--id", required=True); p.add_argument("--pilar", required=True)
    p.add_argument("--titulo", required=True); p.add_argument("--pronto", required=True); p.add_argument("--deps"); p.add_argument("--portao", action="store_true"); p.add_argument("--fase", default="executar")
    p = sp.add_parser("resumo"); p.add_argument("pasta")
    p = sp.add_parser("gsc"); p.add_argument("pasta"); p.add_argument("--marca"); p.add_argument("--confirmar", action="store_true")
    a = ap.parse_args()
    {"init": cmd_init, "proxima": cmd_proxima, "marcar": cmd_marcar, "aprovar": cmd_aprovar, "adicionar": cmd_adicionar, "resumo": cmd_resumo, "gsc": cmd_gsc}[a.cmd](a)

if __name__ == "__main__":
    main()
