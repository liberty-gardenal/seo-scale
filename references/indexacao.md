# Indexação: descobrir, rastrear, renderizar, indexar

Use quando uma página não aparece no Google, quando o relatório "Páginas" do Search Console mostra URL fora do índice, ou antes de pedir indexação em massa. Complementa [tecnico.md](tecnico.md).

## O caminho de uma URL

| Etapa | O que acontece | Como testar |
|---|---|---|
| Descoberta | Google acha a URL por link interno, link externo ou sitemap | `curl -s https://exemplo.com.br/sitemap.xml` e link interno no HTML |
| Rastreio | Googlebot pede a URL; robots.txt e status HTTP decidem | `curl -sIL <url>` e `scripts/sonda.py` |
| Renderização | O Google executa JavaScript em fila separada, depois do HTML | Inspeção de URL, aba "HTML renderizado" |
| Indexação | Google compara com duplicatas, escolhe a canônica, decide se guarda | Relatório "Páginas" e inspeção de URL |

Rastreada não é indexada. Indexada não é ranqueada. Cada etapa tem a sua falha; ache a etapa antes de agir.

## Relatório "Páginas": cada motivo

Abra Search Console > Indexação > Páginas. Clique no motivo, exporte os exemplos e teste 5 URLs com inspeção.

| Motivo | Causa provável | Quando é normal | O que fazer |
|---|---|---|---|
| Rastreada, mas não indexada | Google leu e achou pouco valor: conteúdo fino, repetido, página sem demanda | Tags, paginação, páginas de cidade sem busca | Melhore o conteúdo ou pode a página (301/410). Não peça indexação de novo: não resolve |
| Detectada, mas não indexada | Google conhece a URL e ainda não rastreou: site novo, servidor lento, muitas URLs de baixo valor | Site novo, primeiras semanas | Link interno a partir da home, sitemap limpo, servidor rápido. Se persiste por meses, enxugue URLs fracas |
| Duplicada sem canonical selecionada pelo usuário | Várias URLs com o mesmo conteúdo e nenhuma declara canonical | Parâmetros de rastreio (`?utm_`) | Declare `rel=canonical` na versão certa e alinhe link interno e sitemap |
| Duplicada, o Google escolheu outra canônica | Você declarou uma canonical e o Google preferiu outra: conteúdo quase igual, sinais contraditórios | Versões com parâmetro, http x https | Compare com "Canônica selecionada pelo Google" na inspeção. Diferencie o conteúdo ou aceite a escolha e alinhe sitemap e links |
| Soft 404 | Página responde 200 mas parece vazia ou "não encontrada": busca sem resultado, produto esgotado sem conteúdo, SPA sem rota | Raro | Devolva 404 ou 410 de verdade, ou coloque conteúdo útil. Teste: `curl -sI <url inventada>` deve dar 404 |
| Bloqueada pelo robots.txt | Regra `Disallow` cobre a URL | Busca interna, carrinho, área logada | Se a URL deveria indexar, ajuste o robots. Se quer tirar do índice, libere o rastreio e use `noindex` (bloqueada, o Google não vê o noindex) |
| Excluída por tag noindex | `meta robots` ou `X-Robots-Tag` com noindex | LP de anúncio, obrigado, busca interna | Se foi erro, remova o noindex (confira tema, plugin, `.htaccess`, CDN). Prévia esquecida em produção é a causa clássica. No Yoast, linhas da tabela `wp_yoast_indexable` com `is_robots_noindex=0` vencem a configuração global: tags e autores seguiram indexados até limpar essas linhas |
| Página com redirecionamento | A URL redireciona; o destino é que indexa | Sempre, para URL antiga | Confirme que o destino está indexado. Tire a URL redirecionada do sitemap e dos links internos |
| Não encontrada (404) | URL não existe | Normal para URL removida de propósito | Se tem impressão ou link externo, 301 para a equivalente. Sem equivalente, deixe 404 ou 410. Se é link interno quebrado, corrija o link |
| Erro de servidor (5xx) | Servidor falhou ou estourou tempo | Pico isolado | Veja o log. Persistente derruba a taxa de rastreio. Teste com `curl -sI -A "Googlebot"` e sem user-agent: firewall pode servir 5xx só ao robô |
| Bloqueada devido a 401 ou 403 | Login, firewall, CDN ou regra por user-agent barra o robô | Área logada | Se a página é pública, libere o Googlebot na CDN/WAF. Confirme a identidade do robô por DNS reverso, não só pelo user-agent |

- Página de obrigado indexável (num caso, ela recebia visitas direto da busca, que eram contadas como conversão): `noindex` na URL de conversão e nunca no sitemap. Teste: relatório "Páginas" e meta robots.
- Compare períodos fechados de 28 dias. Mês parcial distorce a comparação mês a mês.

Regra: o relatório conta URLs, não problemas. Priorize pelo que tem impressão ou está no sitemap. Páginas "Excluídas" por motivos esperados não são erro.

## Inspeção de URL

- [ ] Cole a URL na barra do Search Console. Leia "Indexação": rastreada quando, canônica declarada x selecionada pelo Google, sitemap de origem.
- [ ] "Testar URL ativa" mostra o que o Google vê agora, com HTML renderizado e captura. Compare com o `curl`: conteúdo que só aparece no renderizado depende de JavaScript.
- [ ] Canônica selecionada diferente da declarada é o dado mais útil da ferramenta: ele diz qual página o Google acha melhor.
- [ ] Recursos bloqueados (JS, CSS) na renderização explicam página "vazia" no Google.

## Pedido de indexação

- Cota de cerca de 10 URLs por dia por propriedade. Use para home, serviços e páginas novas importantes.
- Não garante indexação nem prazo. Pedir de novo não acelera. O Google indexa o que julga útil.
- A API do Search Console pode listar o sitemap como vazio enquanto a interface mostra "Enviado" (propriedade de domínio enviada por outra conta). Confira `sc-domain:` e a de prefixo.
- Para muitas URLs, o sitemap com `lastmod` real é o caminho; pedido manual não escala.
- Antes de pedir: a URL dá 200, é canônica, está no sitemap e tem link interno. Senão o pedido é desperdício.

## IndexNow (Bing, Yandex e parceiros)

O Google não usa IndexNow. Bing, Yandex, Seznam e Naver usam. Vale para site que publica ou muda muito.

- [ ] Gere uma chave (texto aleatório) e publique em `https://exemplo.com.br/<chave>.txt` com a chave como conteúdo.
- [ ] Avise a cada publicação: `curl "https://api.indexnow.org/indexnow?url=https://exemplo.com.br/pagina&key=<chave>"`.
- [ ] Plugins de WordPress (Yoast, Rank Math) e Cloudflare já fazem o envio. Não duplique.
- Teste: resposta 200 ou 202 e o relatório do Bing Webmaster Tools. Por que importa: parte das IAs de busca usa o índice do Bing.

## Sinais de canonical

O Google trata `rel=canonical` como dica, não ordem. Ele pesa vários sinais juntos:

| Sinal | Regra | Por quê |
|---|---|---|
| `rel=canonical` no head | Um só, URL absoluta, host fixo, autorreferente na página limpa | Duas canonicals ou relativa quebrada são ignoradas |
| Redirect 301 | O destino vira canônica | Sinal forte |
| Link interno | Aponte sempre para a versão canônica, com a mesma barra final | Link para variante vota nela |
| Sitemap | Só URL canônica com 200 | Sitemap com variantes contradiz o head |
| HTTPS e host | Um host oficial | Evita quatro cópias da mesma página |

Nunca canonicalize para uma página de conteúdo diferente (todas as páginas de cidade para a home): o Google ignora e a página some. Nunca combine `noindex` com canonical para outra URL: os sinais se contradizem.
Teste: `curl -s <url> | grep -i canonical` e, no Search Console, canônica declarada x selecionada.

## Paginação

- [ ] Cada página da série com URL própria e canonical autorreferente (`?pagina=2` aponta para si mesma, não para a 1).
- [ ] Links `<a href>` reais entre páginas, não só botão com JavaScript. Rolagem infinita precisa de URL paginada equivalente.
- [ ] O Google não usa mais `rel=prev/next`. Não gaste tempo nisso.
- [ ] Não use `noindex` na página 2 em diante se os itens só são alcançáveis por ela: o Google para de seguir os links.
- [ ] Título da página 2+ com o número ("Blog, página 2") para não duplicar.

## Facetas e parâmetros

Filtros (cor, preço, ordenar) multiplicam URLs. Decida por tipo:

| Tipo | Exemplo | Tratamento |
|---|---|---|
| Filtro com demanda de busca | `/sapatos/pretos/` | URL limpa própria, no sitemap, conteúdo único |
| Filtro sem demanda | `?cor=preto&ordem=preco` | Canonical da página sem parâmetro. Não bloqueie no robots se quer que o Google veja a canonical |
| Combinação infinita ou busca interna | `?q=`, 3 filtros juntos | `Disallow` no robots.txt para poupar rastreio (não tira do índice o que já entrou) |
| Rastreio | `?utm_`, `?gclid` | Canonical limpa |

Escolha uma das duas: robots (poupa rastreio, mas não deixa o Google ler noindex ou canonical) ou canonical/noindex (o Google lê, mas gasta rastreio). Em site pequeno, prefira canonical. Em site com milhares de URLs de filtro, bloqueie o padrão.
A ferramenta de parâmetros de URL do Search Console foi desativada; o controle é seu, no código.

## Crawl budget: quando importa

Importa para site com mais de algumas dezenas de milhares de URLs que mudam com frequência, ou com muitas URLs geradas por filtro. Para site de 5 a 500 páginas, não é o problema: o gargalo é qualidade e link interno.

- [ ] Sintoma real: "Detectada, mas não indexada" crescendo e Estatísticas de rastreamento (Configurações > Estatísticas) com tempo de resposta alto ou muitos 404/301.
- [ ] Ações: tirar URL inútil do sitemap, cortar redirect em cadeia, servir 304 com `ETag`/`Last-Modified`, servidor rápido, podar página sem tráfego (ver a rede de cidades em [casos.md](casos.md)).
- [ ] Google ignora `priority` e `changefreq` do sitemap. Usa `lastmod` só se for confiável (muda quando o conteúdo muda de verdade). Não atualize `lastmod` em todo build: em export estático, `lastmod` pela data do build deixa todas as URLs com a mesma data e o Google passa a ignorá-lo. Gere pela data real de edição ou por hash do conteúdo.
- `noindex` no robots.txt não é suportado desde 2019. Use meta ou cabeçalho.

## JavaScript e renderização

| Quem | Executa JavaScript? | Consequência |
|---|---|---|
| Googlebot | Sim, em segunda fila, com atraso e limite | Conteúdo só no JS demora mais e pode falhar |
| Bingbot | Parcialmente | Não dependa |
| Robôs de IA (GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot e similares) | A maioria não executa (dado externo; confirme no log do site) | Casca vazia significa marca invisível nas IAs |

- [ ] Teste o que a IA vê: `curl -s -A "Mozilla/5.0 (compatible; GPTBot/1.0)" <url>` e procure H1, texto e links. Se não aparecem, nenhuma IA sem JS os lê.
- [ ] Título, canonical, H1, texto principal, links internos e dados estruturados no HTML inicial (SSR, SSG ou prerender).
- [ ] Links de navegação como `<a href>`, nunca `onclick` ou `router.push` sem âncora.
- [ ] Conteúdo atrás de clique (abas, acordeão) montado no HTML, só escondido por CSS.
- [ ] Não deixe `robots.txt` bloquear `/assets/` ou `/_next/`: sem o JS e o CSS, a renderização falha.
- [ ] Rota inexistente em SPA precisa devolver 404 do servidor, não 200 com "não encontrado" desenhado pelo JS (vira soft 404). Receitas em [plataformas.md](plataformas.md).
- Teste do script: `scripts/rastreio.py` lê o site sem JavaScript, como as IAs leem, e aponta casca vazia.
