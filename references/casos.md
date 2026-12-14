# Casos: o que medimos em cada site

Base de evidência do método. Os casos vêm de sites reais e foram generalizados: sem empresa, domínio, pessoa, cidade, nicho estreito ou número exato que identifique o negócio. Ficaram as ordens de grandeza, o antes e o depois da sonda e as lições. "Sem medição" quer dizer que o trabalho foi feito, mas o resultado não foi registrado. Para registrar um caso novo, siga [Como registrar um caso](#como-registrar-um-caso).

## Site de serviços com páginas de cidade em massa (o caso zero)

| Fase | O que aconteceu | Número | Lição |
|---|---|---|---|
| início | Saída do WordPress: URLs antigas caíam na SPA como soft 404 | n/d | 301 para página útil, `410 Gone` para o resto, tudo no `.htaccess` de `public/` |
| início | Cerca de 500 páginas de cidade geradas (100 cidades × 5 temas) | cerca de 20 cliques em mais de um ano, com a maioria indexada | Volume sem busca não traz visita. Mais de um terço foi podado com 301 |
| meses depois | Termos do serviço na cidade-sede na posição 5, com 0 clique | n/d | Local disputado é Perfil do Google + anúncio, não on-page |
| diagnóstico | Centenas de rotas entregavam a mesma casca de ~4 KB, com título e canonical da home | Quase todo clique vinha da marca | HTML próprio por página antes de qualquer texto. Os cliques que não eram de marca vieram de guias nacionais específicos |
| correção | Prerender por página, `llms.txt`, bots de IA liberados, 404 real, redirect em um salto | Sitemap sem erro | Sem medição ainda |
| GEO | O AI Overview para o nome da marca mostrava um produto de outro setor | Linha de base de GEO | Página do fundador + Organization com `@id` |
| local | Perfil do Google com nota 5,0, sem descrição, categoria fraca, telefone errado | Fora do top 10 do mapa nos termos da cidade-sede | Perfil incompleto anula avaliação boa |

Janela posterior: a busca pela marca ficou no topo com CTR alto, um guia nacional ficou entre os três primeiros, e os termos comerciais da cidade ficaram na segunda página, sem clique. Guia traz tráfego de curiosidade, não de compra: meça lead, não visita.

## Termo de fundo de funil local (caso de GEO)

Em 3 meses de trabalho, um serviço financeiro B2B passou a aparecer **em primeiro para o termo de fundo de funil com cidade** nas respostas de IA e no topo do Google. A posição média de todas as buscas no Search Console seguia na segunda página: a média esconde o primeiro lugar no termo principal. Lição: em nicho com busca local específica, um termo de fundo de funil bem atacado chega ao topo do Google e das IAs rápido, mesmo com volume pequeno. Para usar como prova, guarde print datado do termo, da cidade e do aparelho.

## Uma carteira de sites (90 dias de Search Console)

- **Dezenas de propriedades, milhões de impressões, CTR perto de 1%**, a maioria entre as posições 7 e 10. O problema da carteira é CTR, não posição. Levar uma rede de sites de 1% para 2% de CTR valeria dezenas de milhares de cliques por trimestre sem ganhar posição.
- **Quebradas:** um site para outro país com CTR de 0,1% e posição 28 (a home estava no idioma de um terceiro mercado; confira os relatórios de Consultas e Países antes de mexer); sites com CTR de 0,3% a 0,5% em posições boas, o teste mais limpo da tese de CTR.
- **Referências saudáveis (modelo de título):** sites de nicho com intenção alta tiveram CTR de 5% a 16% nas posições 4 a 9. Volume baixo e intenção alta: modelo de precisão, não de escala.
- **Posição ótima, CTR baixa:** sites na posição 5 com CTR de 1,6% a 2%. A posição 5 deveria dar de 5% a 8%: o título é o suspeito.
- **Higiene:** parte das propriedades estava sem acesso pela conta, e outras duplicadas entre domínio e prefixo. Cliente sem acesso é cliente sem medição.
- **Hipóteses para uma rede de sites irmãos (não confirmadas):** título genérico repetido entre os sites; intenção informacional respondida com página comercial; canibalização entre domínios. Teste antes de reescrever: compare as consultas de três sites com CTR alto, médio e baixo. Se as consultas se repetem, o problema é de arquitetura.

## Rede multi-site (um site por cidade, PHP multi-tenant)

- **Queda medida (90 dias, ano contra ano):** os cliques caíram quase pela metade, e todas as cidades caíram. O blog caiu mais, puxado por conteúdo fora do negócio (um artigo popular sobre outro assunto foi a zero). As páginas que vendem caíram cerca de um terço. Perto de 90% das páginas com impressão tinham zero clique.
- **Canibalização:** o termo principal dividido entre os sites de todas as cidades.
- **Sintomas técnicos:** centenas de milhares de páginas indexadas, quase todas sem clique; a queda passou meses sem alerta; a maior parte das sessões era de robô; o ClaudeBot recebia 302 no `.htaccess`.
- **Correções:** 301 do subdomínio `mail.` para `www` em todos os sites, sitemaps enviados, 301 das listagens antigas, título "serviço + cidade + nº de itens", BreadcrumbList, 404 real. Sem medição ainda.
- **Erros:** o canonical usava o host da requisição e confirmou a cópia em `mail.` (canonical e sitemap sempre com host fixo); o canonical corrigido rendeu pouco nos primeiros 10 dias (o Google já ignorava o errado); um envio de arquivo com codificação errada derrubou um site (confira o site no ar depois de cada deploy); falso alarme de "robots bloqueia" porque a CDN barrava só os bots de IA.
- **Lição central:** a vontade era atacar o blog primeiro, mas o ganho barato era técnico.

## Catálogo para outro país (PHP)

- **Antes:** poucos cliques em 90 dias. Nenhum item do catálogo estava num sitemap que funcionasse (o arquivo respondia 200 com erro fatal de PHP), e qualquer slug dava 200. Em metade das páginas de item, o Google escolheu outra URL. O site usava o termo técnico do setor, e a busca usava o termo popular. Muitos artigos não tinham valor, e o LCP passava de 9 s. Mesmo assim, o PageSpeed dava "SEO 100".
- **Pacote de correções:** 301 para uma URL por item, 404 real, `noindex` em filtro vazio, título e H1 por modelo. Sonda 26/52 → 67/67.
- **Decisões:** sem endereço no país-alvo, nada de LocalBusiness nem de Perfil do Google com endereço inventado. Os artigos de cidade sem item ficaram, porque eram a maior fonte de impressões.

## SPA gerada por ferramenta de IA

- **Antes:** o servidor entregava 11 palavras e o canonical da home em qualquer URL. Poucas centenas de páginas indexadas, contra mais de 100 mil URLs nos sitemaps, e as impressões caíram a menos de um terço em três meses.
- **Correção:** um script de servidor gera título, canonical, H1 e conteúdo dentro do `#root`, e o React monta por cima; 404 real; 301 de `www` e `http`. Sonda 26/54 → 60/60.
- **Armadilhas:** o script e o `.htaccess` precisam ficar em `public/`, senão o build volta a ser SPA pura; o slug tem de ser idêntico no servidor e no React.

## Fornecedor industrial (Astro estático, ~30 páginas)

Página-pilar + uma página por estado com conteúdo próprio, schema Service com areaServed, JSON-LD em todas as páginas, `llms.txt`, bots de IA liberados. Uma auditoria de build como critério de saída: 29 problemas → 0. Resultado (90 dias): CTR perto de 7% na posição média 4, uma das referências saudáveis da carteira. Erro: o site foi ao ar com o WhatsApp de exemplo (hoje o `revisar.py` acusa placeholder antes de publicar).

**Achado posterior (sonda):** a CDN do site devolvia **403 para GPTBot, ClaudeBot e PerplexityBot** e deixava passar o Googlebot e o OAI-SearchBot. O `robots.txt` do projeto liberava os bots de IA, mas o robots ao vivo era o gerenciado pela CDN (com "content signals"). Além disso, `http://` fazia dois saltos até `https://www`. Correção: liberar os bots no painel da CDN (não é mudança de código). Lição: robots.txt no repositório não prova nada; teste com o user-agent de cada robô.

## Profissional de saúde (estático)

Cerca de 10 páginas de tratamento e 18 artigos escritos a partir de falas reais de vídeos curtos; schema MedicalWebPage, FAQPage, Person (com registro profissional) e MedicalBusiness ligados por `@id`; foto de 2 MB reduzida para ~110 KB; Perfil do Google criado. Lições:
- Página raiz que só escolhe caminhos não ranqueia.
- No local, o que pesa está fora do site.
- Expectativa em camadas: local → marca → cauda longa → termo próprio.
- Em saúde, nenhuma página de procedimento vai ao ar sem validação do profissional.

Resultado (90 dias): poucos cliques, posição na segunda página. No curto prazo, o canal desse profissional não é busca orgânica, e a conversa com o cliente deve ser sobre isso.

## Outros sites (construídos, sem medição)

- **Site de serviços em Next.js estático:** canonical + hreflang, 6 páginas de serviço. Lição: artigo montado no navegador ranqueia pior. Search Console nunca verificado.
- **Indústria (Next.js + CMS headless):** uma URL por solução, segmento e obra; centenas de notícias mantendo o slug antigo, o que evitou centenas de redirects; home no celular de 5,2 s para 2,6 s.
- **Site institucional (HTML):** 100 posts gerados por script, parecidos entre si; site em modo manutenção por meses (o Google via "em breve").

## Serviço B2B (Next.js): diagnóstico em três frentes

Só o que foi medido.

**Antes:**

| Item | Medido |
|---|---|
| Search Console, 90 dias (dados só desde 3 semanas antes da janela) | Algumas dezenas de cliques e cerca de 2 mil impressões |
| Busca não-marca identificável | 2 cliques; a maior parte dos cliques veio de consultas anônimas |
| Hosts www/http | ~17% das impressões em hosts não canônicos, que respondiam 200 sem redirecionar |
| Sitemap | Nunca enviado ao Search Console (lista vazia), embora o `sitemap.xml` existisse e o robots o citasse |
| Placeholder/teste | Post de teste de publicação automática indexável, no ar e linkado do blog; autores `a-confirmar-*` no sitemap |
| Orgânico no GA4 | **0 evento-chave** (cliques de WhatsApp e envio de formulário existiam, sem marcação) |
| Sonda | 24/27 antes (home e post) |

**Aplicado** (uma mudança por vez, com backup datado):
- 301 de `http` e de `www` para o host oficial em um salto;
- 301 do link quebrado de uma página de serviço;
- `X-Robots-Tag: noindex` na LP de anúncio;
- `/obrigado/` desbloqueado no `robots.txt`;
- post de teste respondendo 410.

**Lições:**
- Sem o código-fonte, o que vive no servidor (`.htaccess`, `robots.txt`) ainda entrega ganho.
- "Lighthouse 100" não via nada disso.
- A pesquisa de intenção mostrou que o termo mais óbvio do serviço era dominado por outro assunto, um golpe: uma intenção por página.
- Antes de qualquer promessa, faltava medir o lead orgânico.

**Segunda rodada (aplicada):** títulos e descrições de 32 páginas trocados no HTML **e** no payload do framework (trocar só o `<head>` fazia a hidratação voltar o texto antigo), cache imutável nos estáticos com hash. Sonda 24/27 → 32/32. Armadilha: republicar o export sobrescreve sitemap, `.htaccess` e os títulos aplicados. A saída é um script de aplicação idempotente, com simulação, reaplicado a cada deploy.

## Clínica com duas unidades (WordPress + Yoast, hospedagem compartilhada)

**Antes:** o orgânico caiu cerca de 40% em um ano, no mesmo mês. CTR perto de 1,4% na posição 9, com a maioria dos cliques vindo de marca. O termo "serviço + cidade-sede" estava na posição 5 com quase nenhum clique. Um post de tema amplo tinha milhares de impressões e CTR perto de zero. TTFB entre 3 e 6 s.

**Feito:** cache de página de verdade (toda resposta gravava cookie, então o cache não guardava nada; achada a causa, o TTFB foi de ~3,5 s para ~1,0 s), cidade no título das páginas de serviço, H1 na home, MedicalClinic por unidade, `noindex` em tags e autores.

**Lições:**
- Rode `curl -sI` e procure `Set-Cookie` antes de culpar o servidor.
- No Yoast, linhas da tabela de indexáveis vencem a configuração global: as tags seguiram indexadas até limpar essas linhas.
- O firewall de hospedagem compartilhada desafia o IP depois de algumas centenas de requisições de rastreio.
- Em YMYL, a publicação fica bloqueada até o profissional validar.

## Clínica com blog forte (WordPress + Rank Math, edição pela API REST)

**Antes:** CTR perto de 1,3% na posição 9. Nove em cada dez cliques vinham de posts informativos. As páginas de serviço caíram da primeira para a terceira página em um ano, e "serviço + cidade-sede" foi da posição 3 para a 11. A API mostrava só cerca de 1/6 dos cliques em consultas listadas; o resto é consulta anônima.

**Feito:**
- `noindex` na página de obrigado, que recebia visitas direto da busca e misturava visita com conversão.
- Canonical nas duplicatas.
- Bloco de link interno para o serviço em uma centena de posts.
- Links quebrados corrigidos.
- Removido o parágrafo do blog automático com links para outra cidade.

**Lições:**
- Blog que traz visita informativa não segura a página que vende: o link interno do post para o serviço é obrigatório.
- Texto gerado por automação precisa de revisão (este citou outra cidade).
- O redirect criado pela API do plugin não funcionou; o canonical resolveu.
- Sem acesso ao GA4 do cliente, o lead orgânico fica sem medição.

## Clínica (estático, hospedagem com CDN)

**Antes:** sonda 24/28. **Feito:** 301 de `www`, robots liberando os robôs de IA por nome, Search Console por prefixo, cache de 1 ano nos estáticos, MedicalClinic, posts novos com `noindex` até a revisão do profissional. Sonda 26/29.

**Lição:** a CDN da hospedagem força `https` antes do `.htaccess`, então o segundo salto de `http://www` não se corrige no arquivo. É limite da plataforma: registre e siga.

## Serviço residencial nos EUA (Next.js exportado, Vercel)

**Feito:** parágrafo próprio para cada bairro com atendimento real (nada de página-modelo), posts a partir de termos de "faça você mesmo" que apareciam nos anúncios, Service por bairro com `areaServed`, `lastmod` por hash do conteúdo. Sonda 27/28. Sem medição de resultado ainda.

**Lições:**
- `lastmod` gerado pela data do build deixava todas as URLs com a mesma data, e o Google ignora `lastmod` que não é confiável.
- A Vercel força `https` antes do `vercel.json` (mesmo limite da CDN acima).
- Os termos pagos de busca mostram o que o cliente do cliente pergunta.

## Como registrar um caso

Ao registrar um caso numa versão que vai ser compartilhada:

- **Descreva pelo tipo, não pelo nicho estreito.** Use "clínica", "serviço B2B" ou "rede multi-site", nunca o nome, a cidade, o domínio ou a combinação de nicho com região.
- **Arredonde os números que viram impressão digital.** Totais de cliques, impressões, páginas e itens viram ordem de grandeza ("cerca de 2 mil", "centenas"). Notas da sonda e porcentagens de antes e depois podem ficar.
- **Escreva falhas como regra.** Se um detalhe constrange o cliente (lead contado errado, conteúdo de saúde sem validação), conte só a regra que ele ensinou.
- **Guarde o caso completo no lugar certo.** A versão com números exatos e nome fica na pasta do cliente, nunca aqui.
