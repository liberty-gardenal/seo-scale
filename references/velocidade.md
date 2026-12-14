# Velocidade e Core Web Vitals

Use ao medir ou corrigir lentidão de um site. Ataque pela métrica que falha no campo, nunca pela nota de laboratório.

## As três métricas

| Métrica | Mede | Bom | Precisa melhorar | Ruim |
|---|---|---|---|---|
| LCP (maior elemento visível) | Carregamento | até 2,5 s | 2,5 a 4 s | acima de 4 s |
| INP (interação até a resposta) | Resposta ao toque e clique | até 200 ms | 200 a 500 ms | acima de 500 ms |
| CLS (deslocamento de layout) | Estabilidade visual | até 0,1 | 0,1 a 0,25 | acima de 0,25 |

- O INP substituiu o FID em março de 2024. Dado antigo com FID não vale.
- A avaliação usa o **percentil 75** dos acessos reais, separado em celular e computador. A página passa quando as três métricas estão em "bom" no p75.
- TTFB (tempo até o primeiro byte) não é Core Web Vital, mas LCP não fica bom com TTFB ruim. Alvo de referência: até 800 ms no p75.
- Experiência de página é um sinal entre muitos. Conteúdo relevante vence página rápida e vazia. Velocidade importa mais para conversão e para não perder o visitante.

## Campo x laboratório

| | Campo (dado real) | Laboratório (simulado) |
|---|---|---|
| Fonte | CrUX: Chrome de usuários reais, janela de 28 dias | Lighthouse, PageSpeed Insights (parte "diagnóstico") |
| Serve para | Saber se o site passa. É o que o Google usa | Achar a causa e testar correção antes de publicar |
| Limite | Sem dado em site com pouco tráfego; atraso de semanas | Um aparelho, uma rede, uma visita. Não mede INP de verdade |

- [ ] Primeiro olhe o campo: Search Console > Experiência > Core Web Vitals (agrupa URLs por problema) e a seção "Descobrir a experiência real" do PageSpeed Insights.
- [ ] Sem dado de campo (site novo ou pouco acessado): use laboratório como estimativa e diga isso. Considere medir no próprio site com a biblioteca `web-vitals` enviando ao GA4.
- [ ] Origem x URL: o CrUX mostra a origem inteira quando a URL não tem tráfego suficiente.
- Teste: `python3 scripts/velocidade.py https://exemplo.com.br/ --estrategia mobile` traz campo (CrUX) e laboratório da API do PageSpeed. A API pode dar 429; tente de novo mais tarde ou use o PSI no navegador.

## LCP: causas e correções

O elemento do LCP quase sempre é a imagem do herói ou o título. Descubra qual é (PSI, "Elemento de LCP") antes de agir.

- [ ] **Imagem do herói sem `loading="lazy"`.** Lazy no elemento do topo atrasa o LCP. Lazy só abaixo da dobra.
- [ ] **`fetchpriority="high"`** na imagem do herói, para o navegador buscá-la primeiro.
- [ ] **`<link rel="preload" as="image">`** quando o herói é `background-image` no CSS ou escolhido por JS (o navegador só descobre tarde).
- [ ] **Formato moderno:** AVIF ou WebP, com JPEG de fallback. Por quê: 30% a 70% menor em geral (dado externo; meça o seu arquivo).
- [ ] **`srcset` e `sizes`:** celular não baixa imagem de 2400 px. Imagem do herói de 2 MB deve cair para dezenas de KB (um site foi de 2 MB para ~110 KB, ver [casos.md](casos.md)).
- [ ] **Vídeo de fundo no topo:** troque por imagem de pôster no mobile e carregue o vídeo depois, ou remova. Um site tirou 13,8 MB assim.
- [ ] **CSS e fontes que bloqueiam renderização:** inline do CSS crítico, resto assíncrono.
- [ ] **TTFB alto:** cache de página, CDN, banco de dados e PHP lentos. Teste: `curl -o /dev/null -s -w "%{time_starttransfer}\n" <url>`.
- [ ] **Redirecionamento antes da página:** cada salto soma. Meta de um salto (ver [tecnico.md](tecnico.md)).

## INP: causas e correções

INP é problema de JavaScript na thread principal.

- [ ] **JS de terceiros:** chat, pixels, mapas, tag manager lotado. Liste por peso no PSI e remova o que não gera lead. Carregue o resto depois da interação ou com atraso.
- [ ] **Hidratação pesada** (React, Next, Vue): menos componentes de cliente, hidratação parcial (Astro islands, Server Components), dividir bundle por rota.
- [ ] **Tarefas longas** (acima de 50 ms): quebre em pedaços, adie o que não é visível.
- [ ] **Handler de clique que faz trabalho síncrono pesado:** responda primeiro (feedback visual), processe depois.
- [ ] **Página com DOM enorme** (milhares de nós): menos nós, listas virtualizadas.
- Teste: DevTools > Performance, interaja e procure tarefa longa; ou a extensão Web Vitals.

## CLS: causas e correções

- [ ] **Imagem e vídeo sem `width` e `height`** (ou `aspect-ratio`): o navegador reserva o espaço.
- [ ] **Fontes:** `font-display: swap` (ou `optional`), `preload` da fonte principal em WOFF2 e fonte de fallback com métrica ajustada (`size-adjust`). Menos famílias e pesos.
- [ ] **Banner, cookie e anúncio** inseridos acima do conteúdo: reserve o espaço ou fixe em overlay.
- [ ] **Embeds com fachada:** YouTube, Maps e Instagram só no clique, com imagem e proporção fixas. Poupa LCP, INP e CLS juntos.
- [ ] **Conteúdo injetado por JS acima de algo já pintado:** reserve altura.

## Entrega: servidor, cache e rede

- [ ] **Cache:** HTML sem cache longo; JS e CSS com hash no nome e `Cache-Control: public, max-age=31536000, immutable`. Imagens e fontes versionadas igual. `sonda.py` confere.
- [ ] **Compressão:** Brotli onde houver, gzip no resto, para HTML, CSS, JS, SVG e JSON. Teste: `curl -sI -H "Accept-Encoding: br,gzip" <url> | grep -i content-encoding`.
- [ ] **HTTP/2 ou HTTP/3:** `curl -sI --http2 <url>` e `--http3` se houver. Em hospedagem compartilhada, geralmente já vem.
- [ ] **CDN** em frente (Cloudflare e afins) para estático e, se der, HTML cacheado. Cuidado: a CDN pode trocar o `robots.txt` e bloquear robôs de IA (ver [plataformas.md](plataformas.md)).
- [ ] **Preconnect** só para 1 ou 2 origens críticas (fonte, CDN de imagem). Muitos `preconnect` atrapalham.
- [ ] **TTFB alto com cache ligado:** procure `Set-Cookie` na resposta pública (`curl -sI`). Cookie em toda resposta impede o cache de página; num caso medido, o TTFB caiu de ~3,5 s para ~1,0 s depois de tirar o cookie ([plataformas.md](plataformas.md)).

## Ordem de ataque

1. Meça o campo e ache qual métrica falha, em qual dispositivo, em quais URLs (Search Console).
2. TTFB e redirecionamentos: se o servidor demora, nada mais compensa.
3. LCP: imagem do herói (formato, tamanho, prioridade), depois vídeo e CSS bloqueante.
4. CLS: dimensões, fontes, banners. Costuma ser rápido e barato.
5. INP: terceiros e JS. É o mais caro; faça por último, a menos que seja a única métrica ruim.
6. Publique uma mudança por vez (ver [producao.md](producao.md)) e remeça. O campo leva cerca de 28 dias para refletir.

## Como medir

| Ferramenta | Dá | Uso |
|---|---|---|
| `scripts/velocidade.py` | Campo + laboratório pela API do PSI, e checagem local (peso do HTML, compressão, cache, formato de imagem, lazy no herói) | Linha de base e depois |
| PageSpeed Insights | CrUX da URL e da origem, mais Lighthouse | Conferir um caso |
| CrUX (API ou relatório no BigQuery) | Histórico mensal do campo | Tendência de meses |
| Search Console, relatório de Core Web Vitals | URLs agrupadas por problema, celular e computador | Priorizar |
| `scripts/seo_scale.py auditar` | Inclui velocidade na nota do pilar | Placar geral |

Meça o celular, em rede lenta simulada, e repita 3 vezes (laboratório varia).

## O que não fazer

- [ ] Não persiga nota 100 do Lighthouse. Por quê: ela é laboratório; o Google avalia o campo.
- [ ] Não adie JS que o usuário precisa só para melhorar o laboratório e piorar o INP.
- [ ] Não use plugin de "otimização com um clique" sem testar: minificar e combinar JS quebra formulário e botão de WhatsApp. Teste o lead depois.
- [ ] Não comprima imagem a ponto de borrar a foto do produto ou do profissional.
- [ ] Não declare vitória antes de 28 dias de campo. Antes disso, só laboratório.
