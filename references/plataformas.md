# Plataformas: armadilhas e receitas

Use depois de descobrir onde está o código-fonte e qual plataforma serve o site ([producao.md](producao.md)). Cada seção diz o que quebra, o que corrigir e como testar. Teste universal: `curl -sIL <url>` e `curl -s <url> | grep -iE "<title|canonical|<h1"`.

## WordPress

- [ ] **Um plugin de SEO só** (Yoast ou Rank Math). Dois plugins geram dois canonicals, dois sitemaps e dois JSON-LD. Teste: conte `canonical` no HTML.
- [ ] **Sitemap do plugin** (`/sitemap_index.xml` ou `/sitemap.xml`): desligue o sitemap nativo do WordPress (`/wp-sitemap.xml`) se o plugin gera outro. Abra o arquivo; já houve sitemap com 200 e erro de PHP no corpo. Envie no Search Console.
- [ ] **Páginas de anexo** (uma URL por imagem): redirecione o anexo para o arquivo ou para o post. Rank Math e Yoast têm a opção. Por quê: dezenas de páginas vazias.
- [ ] **Tags, categorias e arquivos de autor/data finos:** `noindex` nos que têm poucos itens ou conteúdo repetido; mantenha categoria com texto próprio.
- [ ] **Yoast e linhas antigas:** registros de `wp_yoast_indexable` com `is_robots_noindex=0` vencem a configuração global; tags e autores seguem indexados até limpar essas linhas. Teste: meta robots de uma tag no HTML.
- [ ] **Rank Math pela API REST:** num caso medido, o redirect 301 criado pela API não funcionou; o canonical resolveu a duplicata. Confira cada redirect com `curl -sI` depois de criar.
- [ ] **Página de obrigado indexável** conta lead falso (quem chega direto pela busca dispara a conversão) e gasta impressão: `noindex` e fora do sitemap.
- [ ] **Texto de automação e campos personalizados:** blog automático já inseriu parágrafo com links para outra cidade; campos ACF já tinham valores conflitantes no mesmo texto clínico. Revise o HTML final com `scripts/revisar.py texto URL` antes de publicar.
- [ ] **Busca interna** (`/?s=`) com `noindex` e `Disallow: /?s=` e `/search/`.
- [ ] **Permalink:** `/%postname%/`. Mudar a estrutura depois pede 301 de tudo ([migracao.md](migracao.md)).
- [ ] **"Desencorajar mecanismos de busca"** (Configurações > Leitura) marcado em produção é a causa clássica de site fora do Google. Confira `meta robots` no HTML.
- [ ] **Plugins de cache** (WP Rocket, LiteSpeed Cache, W3 Total Cache): limpe o cache depois de mudar SEO. Minificar e adiar JS pode quebrar formulário; teste o lead.
- [ ] **Cookie em toda resposta anula o cache de página.** Num caso medido, o TTFB ficava entre 3 e 6 s porque cada página pública gravava cookie e o plugin de cache não guardava nada; achada a causa, caiu de ~3,5 s para ~1,0 s. Teste: `curl -sI https://exemplo.com.br/ | grep -i set-cookie` sem estar logado. Cookie com `domain=` de sufixo público (ex.: `.com.br`) é rejeitado pelo navegador: remover o cabeçalho por mu-plugin não muda nada para o visitante. Plugin de sessão grava em tabela própria: mexa pela API do plugin, não em `wp_options`.
- [ ] **`.htaccess`:** redirects próprios vão **acima** do bloco `# BEGIN WordPress`, senão o WP os atropela. O WordPress reescreve o bloco dele, o seu fica seguro fora dele. Receita em [templates/servidor/htaccess-seo.conf](../templates/servidor/htaccess-seo.conf).
- [ ] **Host:** `Configurações > Geral` com a URL oficial (https, host único). Divergência gera canonical errado.
- [ ] **Temas e page builders** (Elementor, Divi) geram HTML pesado; meça LCP e INP ([velocidade.md](velocidade.md)).
- [ ] Atualize plugins: site invadido vira spam indexado (Soft 404, páginas japonesas). Procure `site:exemplo.com.br` com termos estranhos.

## Next.js

- [ ] **App Router:** use `generateMetadata` ou o objeto `metadata` por rota (título, descrição, `alternates.canonical`, `robots`). Defina `metadataBase` com o host oficial: sem ele, canonical e Open Graph saem relativos ou com localhost.
- [ ] **Escolha de renderização:** páginas de conteúdo em SSG ou ISR (`revalidate`); SSR só para o que muda por requisição. Por quê: HTML pronto e TTFB baixo. Teste: `curl` mostra o texto sem JS.
- [ ] **`output: 'export'` (site estático):** o HTML sai com título certo, mas a hidratação pode **reverter** título e descrição para os da raiz se o metadata do cliente divergir. Confira com navegador headless depois da hidratação, não só com `curl`. Corpo de página exportada não se edita à mão (ver producao.md).
- [ ] **`app/sitemap.ts` e `app/robots.ts`:** gere o sitemap da lista real de páginas (`lastmod` verdadeiro) e o robots apontando para ele. Em export, vira arquivo estático no build.
- [ ] **404:** `notFound()` e `app/not-found.tsx` devolvem status 404 em SSR. Em export estático, o servidor precisa servir `404.html` com status 404 (nginx `error_page`, `.htaccess` `ErrorDocument`). Teste: `curl -sI /rota-inventada`.
- [ ] **Republicar o export sobrescreve** `sitemap.xml`, `.htaccess` e qualquer título aplicado direto no HTML. Regras de servidor ficam em `public/`; títulos, na fonte. Sem a fonte, script de aplicação idempotente, com simulação, reaplicado a cada deploy ([producao.md](producao.md)).
- [ ] **`lastmod` pela data do build** deixa todas as URLs com a mesma data e o Google passa a ignorar o campo. Gere pela data real de edição ou por hash do conteúdo.
- [ ] **`trailingSlash`:** escolha um e mantenha igual ao canonical e ao sitemap.
- [ ] **`next/image`:** use `priority` na imagem do herói (vira `fetchpriority`), `sizes` correto.
- [ ] **JSON-LD:** `<script type="application/ld+json">` no componente do servidor.
- [ ] **Previews da Vercel** (`*.vercel.app`) indexadas: `noindex` fora de produção e canonical para o domínio.
- [ ] **A Vercel força `https` antes do `vercel.json`:** `http://www` pode dar dois saltos e não há como juntar no arquivo. É limite da plataforma; registre e não gaste tempo.

## SPA (React, Vite, Lovable, Bolt, Create React App)

O problema: toda rota entrega a mesma casca vazia, com o título da home. Google renderiza com atraso, IAs não renderizam. Não confie no verde: abra o `curl`.

- [ ] **Prerender no build** (vite-plugin-prerender, react-snap, Vike, ou migrar rotas de conteúdo para Next/Astro): um HTML por rota, com título, canonical, H1 e texto.
- [ ] **Sem trocar de stack:** um script de servidor (PHP ou Node) que lê a rota e injeta título, descrição, canonical, H1 e conteúdo dentro do `#root`. Ele precisa de uma lista de rotas conhecidas. Evite `sub_filter` do nginx: é frágil.
- [ ] **Arquivos de servidor em `public/`:** `robots.txt`, `sitemap.xml`, `.htaccess`, `llms.txt`, `_redirects`. Tudo o que não está em `public/` o build apaga.
- [ ] **404 real:** o padrão de SPA é `try_files ... /index.html`, que devolve 200 para tudo (soft 404). Use lista de rotas conhecidas e 404 para o resto; limitação e receita nos templates de servidor.
- [ ] **Título por rota:** `react-helmet-async` só ajuda o Google (que renderiza); IAs e Bing precisam do HTML inicial.
- [ ] **Links:** `<a href>` reais (`Link`), não `onClick`.
- [ ] **Sitemap gerado no build** a partir da lista de rotas, não escrito à mão.
- [ ] Ferramentas de IA geradoras (Lovable, Bolt) criam rotas de teste e placeholders: tire do sitemap e responda 404 ou `noindex`.

## Astro e sites estáticos (Hugo, Eleventy, HTML puro)

- [ ] HTML pronto por página: ótimo para SEO e GEO. Ainda confira título único, canonical e sitemap (`@astrojs/sitemap`, `site:` no config com o host oficial).
- [ ] `trailingSlash` e `build.format` coerentes com o servidor, senão cada URL tem dois endereços.
- [ ] 404 estático (`404.html`) servido com status 404 pelo servidor.
- [ ] Redirects: arquivo da hospedagem (`_redirects`, `vercel.json`, `netlify.toml`) ou `.htaccess`/nginx.
- [ ] Islands e JS só onde precisa; bom para INP.

## Wix, Squarespace, Webflow

| Plataforma | Dá para mexer | Não dá ou é limitado |
|---|---|---|
| Wix | Título, descrição, slug, canonical por página, `noindex`, redirects 301 (gerenciador), JSON-LD por página (campo avançado), robots.txt (editor próprio) | Cabeçalhos HTTP, `.htaccess`, HTML do servidor. HTML pesado; LCP e INP limitados |
| Squarespace | Título, descrição, slug, `noindex`, 301 (painel URL Mappings), JSON-LD por injeção de código | Cabeçalhos, `robots.txt` livre, estrutura de URL fixa (`/blog/`) |
| Webflow | Quase tudo no HTML: título, canonical, JSON-LD, 301, sitemap automático, `noindex` | Cabeçalhos HTTP próprios (usa a CDN deles), `.htaccess` |

- [ ] Em todas: domínio principal com redirect do secundário configurado no painel, um host.
- [ ] Sem acesso ao servidor, o que não dá para mudar vira recomendação (ou migração, ver [migracao.md](migracao.md)).
- [ ] Teste: `curl -sI` para ver o que a plataforma envia; só o que aparece ali é o que existe.

## Shopify

- [ ] **URLs duplicadas:** o mesmo produto existe em `/products/x` e `/collections/y/products/x`. O tema deve ter canonical para `/products/x`. Confira com `curl`; temas antigos ou editados perdem isso.
- [ ] **Links internos** da coleção devem apontar para a URL canônica do produto (`{{ product.url }}` sem `within: collection`).
- [ ] **Filtros de coleção** (`?filter.`) e ordenações: canonical da coleção limpa; combinações sem demanda fora do índice.
- [ ] **Tags** (`/collections/x/tag`): `noindex` ou canonical, são páginas finas.
- [ ] **`robots.txt`** editável pelo `robots.txt.liquid`; sitemap automático em `/sitemap.xml` (não edite, só envie).
- [ ] **Variantes:** uma URL por produto com `?variant=`; canonical sem o parâmetro.
- [ ] **Produto esgotado:** mantenha a página com `availability` `OutOfStock`; não apague. Descontinuado: 301 para a categoria.
- [ ] **JSON-LD de Product** do tema muitas vezes duplica o do app de avaliações: veja no Rich Results Test.
- [ ] Apps de terceiros inflam JS: remova os que não pagam o peso.

## PHP sob medida e multi-tenant

- [ ] **Canonical com host fixo por tenant** (tabela de domínios oficiais), nunca `$_SERVER['HTTP_HOST']`. Por quê: numa rede de sites, o host da requisição confirmou a cópia em `mail.` como canônica.
- [ ] **Allowlist de hosts:** host desconhecido responde 404 ou 301 ao oficial; nunca serve o site.
- [ ] **Sitemap por domínio**, gerado do banco, com só URLs 200; um `robots.txt` por domínio apontando para o sitemap dele.
- [ ] **404 de verdade:** `http_response_code(404)` antes de qualquer saída; página "não encontrada" com 200 é soft 404.
- [ ] **Erro fatal com 200:** em produção, `display_errors` desligado e status 500 no erro, senão o sitemap sai 200 com erro no corpo.
- [ ] **Canibalização entre tenants:** o mesmo texto em N domínios pede conteúdo próprio por domínio ou consolidação. Teste a sobreposição de consultas no Search Console antes de reescrever em massa.
- [ ] **Redirect no PHP** com `301` e `exit`, um salto, sem montar cadeia.
- [ ] Logs separados por domínio para ver o acesso dos robôs.

## Hospedagem compartilhada (cPanel, Apache)

- [ ] Regras vivem no `.htaccess` da raiz pública (`public_html`). Faça backup antes; erro de sintaxe derruba o site com 500.
- [ ] Host único e HTTPS no `.htaccess` ([modelo](../templates/servidor/htaccess-seo.conf)); ative o SSL (AutoSSL) antes de forçar https.
- [ ] Versão do PHP atual e OPcache no painel; cache e compressão do Apache (`mod_deflate`, `mod_expires`) normalmente já existem.
- [ ] **Subdomínios esquecidos** (`mail.`, `webmail.`, `cpanel.`, `ftp.`) que respondem o site: redirecione para o oficial.
- [ ] Pasta de domínio adicional: confira que o `.htaccess` do domínio-pai não aplica regra no filho.
- [ ] Limites de recurso e firewall do provedor podem barrar robôs com 403; teste com o user-agent de cada robô.
- [ ] **Firewall contra rastreio:** depois de algumas centenas de requisições, o provedor desafia ou bloqueia o IP. Rastreie de um IP só, com pausa (`rastreio.py --atraso 0.5` ou mais), e avise o cliente antes.
- [ ] **Bot de IA barrado antes do site:** a página 403 do GPTBot ou do ClaudeBot pode ser da hospedagem, não do WordPress. Libere no painel do provedor; o `robots.txt` não resolve.
- [ ] **CDN da hospedagem força `https` antes do `.htaccess`:** o segundo salto de `http://www` não se corrige no arquivo. Limite da plataforma: registre e siga.
- [ ] **`.htaccess` em subpasta** substitui as regras de rewrite da raiz para aquela pasta: copie as regras de host e https para ele ou use `RewriteOptions inherit`.

## VPS com nginx, Traefik e Cloudflare

- [ ] **Atrás de proxy:** o app e o Apache só sabem que é HTTPS se receberem `X-Forwarded-Proto`. Sem isso, o redirect para https cria loop. Teste: `curl -sIL` conta saltos e vê o loop.
- [ ] **Traefik:** redirect de host por middleware `redirectregex` ou `redirectscheme` no roteador, um salto. Cuidado com roteador que pega host errado e responde 200 para qualquer nome.
- [ ] **Cloudflare:**
  - Painel > Segurança > Bots: o bloqueio de bots de IA e o "AI Crawl Control" bloqueiam GPTBot, ClaudeBot e outros com 403 independentemente do seu robots.txt. Revise a decisão com o dono.
  - **robots.txt gerenciado:** a Cloudflare pode acrescentar ou substituir o conteúdo do `robots.txt` (sinais de conteúdo e bloqueio de treino). Compare `curl -s https://exemplo.com.br/robots.txt` com o arquivo do projeto.
  - "Bot Fight Mode" e regras de WAF podem dar desafio ou 403 ao Googlebot. Teste com o user-agent e use a verificação de bot verificado.
  - Cache de HTML: se ligado, limpe após mudar canonical e redirect.
  - Redirecionamentos por Page/Redirect Rules aparecem como 301 vindo da CDN; some as camadas ao contar saltos.
- [ ] **HSTS** só depois de ter certeza do HTTPS em todos os subdomínios.
- [ ] `sonda.py` testa o user-agent de cada robô de IA contra a CDN; rode depois de qualquer mudança de painel.
- [ ] **Falsos positivos da sonda:** "Googlebot 403" com user-agent falsificado pode ser a CDN validando o IP do Google (o Googlebot real passa; confirme na inspeção de URL do Search Console). "GPTBot 429" é limite de taxa, não bloqueio.
- [ ] Mudança em CDN, DNS ou painel é instrução para o responsável, não ação direta (ver producao.md).
