# SEO Scale

**Skill de SEO e GEO para o Claude Code.** Audita um site inteiro, dá nota por pilar, monta o backlog em ordem de impacto, aplica as correções com segurança e mede antes e depois. Também cobre o Google (SEO) e as respostas das IAs (GEO: ChatGPT, Gemini, Perplexity, AI Overview).

> SEO te coloca no Google. GEO te coloca dentro da resposta da IA.

O método não é teoria. Cada regra veio de um caso medido em sites reais (serviços, clínicas, indústria, B2B, rede multi-site com centenas de milhares de páginas indexadas). Os casos estão generalizados, sem nada que identifique o negócio, em [`references/casos.md`](references/casos.md).

```mermaid
flowchart LR
    A["Passo 0<br/>Search Console"] --> B["Auditar<br/>seo_scale.py"]
    B --> C["Backlog<br/>por prioridade"]
    C --> D["Executar<br/>1 mudança por vez"]
    D --> E["Medir<br/>comparar antes x depois"]
    E -->|"ciclo mensal"| B
```

## O que ele verifica

| Pilar | Exemplos do que acha | Script |
|---|---|---|
| **Técnico** | host duplicado (http/www), soft 404, SPA com casca vazia, canonical errado, sitemap que responde 200 com erro, URL do sitemap que não dá 200, cadeia de redirect, órfãs, profundidade, página de teste indexável, hreflang sem retorno | `sonda.py` · `rastreio.py` |
| **Conteúdo** | título e descrição ausentes, longos ou duplicados, H1, páginas finas, duplicado e quase-duplicado, zona de ataque (posição 8 a 20), lacuna de CTR, canibalização, decaimento | `rastreio.py` · `oportunidades.py` · `revisar.py` |
| **Velocidade** | Core Web Vitals de campo (LCP, INP, CLS), laboratório, TTFB, compressão, imagem LCP com lazy, cache de estáticos | `velocidade.py` |
| **IA/GEO** | robôs de IA bloqueados no servidor ou na CDN (testados com o user-agent real), entidade com `@id`, schema válido, FAQ visível, presença nas respostas das IAs | `sonda.py` · `schema.py` · `geo.py` |
| **Autoridade** | NAP do schema x página, Perfil do Google, avaliações, menções | `schema.py` + checklist |
| **Medição** | Search Console verificado, sitemap enviado, eventos-chave no GA4 | `gsc.py` + checklist |

O que script nenhum vê (intenção da SERP, mapa, AI Overview, concorrência, qualidade real do texto) está no [checklist mestre](checklists/auditoria-completa.md) e no [diagnóstico em três frentes](references/diagnostico-3-frentes.md).

## Instalar

```bash
git clone https://github.com/liberty-gardenal/seo-scale.git
cd seo-scale
./install.sh            # cria o link ~/.claude/skills/seo-scale -> esta pasta
```

Requisitos: Python 3.9 ou mais novo. Nenhuma dependência externa. Depois de instalar, no Claude Code basta pedir "audita o SEO de exemplo.com.br" ou chamar `/seo-scale`.

## Uso direto pelo terminal

```bash
S=~/.claude/skills/seo-scale

# ambiente (credenciais aparecem só como sim/não)
python3 $S/scripts/seo_scale.py checar

# auditoria completa: nota por pilar + 00-auditoria.md + backlog.csv
python3 $S/scripts/seo_scale.py auditar https://exemplo.com.br --pasta ./seo

# versão rápida (30 páginas, sem PageSpeed)
python3 $S/scripts/seo_scale.py auditar https://exemplo.com.br --pasta ./seo --rapido

# depois das correções: o que melhorou e o que regrediu
python3 $S/scripts/seo_scale.py comparar seo/medicoes/2026-12-01/auditoria.json seo/medicoes/2026-12-30/auditoria.json

# Search Console (só leitura) e oportunidades
python3 $S/scripts/gsc.py inicio exemplo.com.br --pasta ./seo --marca "exemplo"
python3 $S/scripts/oportunidades.py --gsc seo/medicoes/<data>/gsc-<data>.json --md seo/oportunidades.md

# revisar texto antes de publicar
python3 $S/scripts/revisar.py texto rascunho.md --ymyl
```

Saída padrão em `<projeto>/seo/`: `00-auditoria.md`, `backlog.csv` e `medicoes/AAAA-MM-DD/` com os brutos de cada ferramenta. Nova medição sempre vira pasta nova.

## Credenciais (opcionais)

Nada é obrigatório para auditar. Para ler o Search Console e o PageSpeed com mais cota:

| Variável | Para quê |
|---|---|
| `SEO_GOOGLE_CLIENT_ID`, `SEO_GOOGLE_CLIENT_SECRET`, `SEO_GOOGLE_REFRESH_TOKEN` | Search Console com refresh token pronto |
| `SEO_OAUTH_CLIENT_FILE` | `client_secret.json` de app OAuth "Desktop", para `gsc.py auth` |
| `SEO_TOKEN_FILE` | onde guardar o token (padrão `~/.config/seo-scale/token.json`) |
| `SEO_PSI_KEY` | chave da API PageSpeed Insights |

Credencial nunca vai para o repositório, para a pasta de saída ou para o chat. Escritas no Search Console exigem `--confirmar`.

## Estrutura

```
SKILL.md                  ponto de entrada da skill (leis, pilares, modos, scripts)
scripts/                  ferramentas em Python (só biblioteca padrão)
  seo_scale.py            orquestrador: auditar, comparar, relatorio, checar
  comum.py                rede, leitura de HTML, robots, sitemap e o contrato de achados
  sonda.py rastreio.py schema.py velocidade.py gsc.py oportunidades.py revisar.py geo.py estado.py triagem_gsc.py
references/               o método, um arquivo por assunto
checklists/               checklist mestre de auditoria
templates/                estrutura 24 h, relatório 30 dias, brief de página, schema JSON-LD, servidor (.htaccess, nginx, robots, llms.txt)
tests/                    testes com servidor local (sem internet)
```

## Regras que a skill segue

- Base técnica antes de conteúdo; HTML próprio por página; não confiar no verde.
- Uma mudança por vez em produção, com backup, reversão escrita e verificação.
- Nada sobe sem aprovação do dono do site. DNS, CDN e Perfil do Google viram instrução.
- Promete-se entrega e medição. Posição, data de indexação e resposta de IA nunca.
- Nenhum número sem fonte. GEO é medido com perguntas fixas, 3 repetições por motor: tendência, não prova.

## Testes

```bash
python3 -m unittest discover -s tests -t . -v
```

Os testes sobem um servidor HTTP local com sites de exemplo e não dependem de internet.

## Licença

[MIT](LICENSE): use, modifique e distribua à vontade, inclusive em trabalho comercial, mantendo o aviso de copyright. O software vem sem garantia.
