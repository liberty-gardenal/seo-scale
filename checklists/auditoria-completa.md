# Checklist mestre de auditoria

Use para auditar um site inteiro, uma vez por trimestre e antes de qualquer proposta. Cada item tem número, gravidade, como verificar e correção.

## Como usar

1. Rode primeiro `python3 scripts/seo_scale.py auditar URL --pasta PROJETO/seo`. Ele executa os scripts e cobre automaticamente os itens marcados com o nome do script (`rastreio.py`, `sonda.py`, `oportunidades.py`, `geo.py`, `schema.py`).
2. Faça à mão o resto (coluna marcada como "manual").
3. Marque cada item como passa, falha ou n/a. Registre a evidência (print, URL, número com data).
4. Ordene as falhas: **crítico** (impede o Google de ler, indexar ou confiar), **importante** (limita o resultado), **menor** (polimento).
5. Ataque nesta ordem: Técnico, Conteúdo, IA/GEO; Autoridade e Medição começam no dia 1, em paralelo.
6. Nunca confie no verde: abra o arquivo, teste a URL inventada, leia o HTML sem JavaScript (lei 6).
7. Salve a auditoria em `PROJETO/seo/medicoes/<AAAA-MM-DD>/` sem sobrescrever a anterior.

Gravidade: crítico = corrija já; importante = próximos 30 dias; menor = quando houver tempo.

Detalhes de cada área: [tecnico.md](../references/tecnico.md), [indexacao.md](../references/indexacao.md), [dados-estruturados.md](../references/dados-estruturados.md), [velocidade.md](../references/velocidade.md), [internacional.md](../references/internacional.md), [on-page.md](../references/on-page.md), [arquitetura-e-links.md](../references/arquitetura-e-links.md), [conteudo-com-ia-e-eeat.md](../references/conteudo-com-ia-e-eeat.md), [geo.md](../references/geo.md), [local-e-autoridade.md](../references/local-e-autoridade.md).

## Pilar Técnico

### Rastreio e indexação

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 1 | O site aparece no Google (`site:exemplo.com.br` retorna páginas) | crítico | manual: busca `site:`; Search Console, Páginas | Se zero, ver noindex, robots e verificação da propriedade |
| 2 | Search Console verificado, com a propriedade de domínio | crítico | manual: Search Console; `gsc.py sites` | Verificar por DNS; nunca duas propriedades para o mesmo site sem motivo |
| 3 | Nenhuma página importante com `noindex` por engano | crítico | `rastreio.py`; `sonda.py` | Remover a meta `noindex` ou o cabeçalho `X-Robots-Tag` |
| 4 | Páginas importantes indexadas (relatório Páginas) | crítico | manual: Search Console, Indexação de páginas | Tratar cada motivo de exclusão; pedir indexação das que vendem |
| 5 | Motivos de exclusão revisados (rastreada e não indexada, descoberta e não indexada) | importante | manual: Search Console, Páginas | Melhorar conteúdo e links internos; juntar ou podar o que é fino |
| 6 | Páginas indexadas sem tráfego em 12 meses mapeadas | importante | `oportunidades.py`; manual: Search Console, Desempenho | Atualizar, juntar, 301 ou 410 (ver conteudo-com-ia-e-eeat.md) |
| 7 | Soft 404 inexistentes | importante | manual: Search Console, Páginas; `sonda.py` | Devolver 404 ou 410 reais, ou conteúdo útil |
| 8 | Erros de servidor (5xx) ausentes | crítico | manual: Search Console, Estatísticas de rastreamento | Corrigir hospedagem, PHP ou banco; acompanhar por 7 dias |
| 9 | Orçamento de rastreio não consumido por URLs inúteis (parâmetros, filtros, busca interna) | importante | manual: Estatísticas de rastreamento; `rastreio.py` | Canonical, noindex e robots nas URLs de baixo valor |
| 10 | URL inspecionada mostra o HTML renderizado com o conteúdo | importante | manual: Inspeção de URL, Testar URL ao vivo | Resolver bloqueio de recursos ou renderização em JS |
| 11 | Nenhuma ação manual no Search Console | crítico | manual: Search Console, Ações manuais | Corrigir, documentar e enviar reconsideração |
| 12 | Problemas de segurança ausentes (malware, invasão) | crítico | manual: Search Console, Problemas de segurança | Limpar o site, trocar senhas, atualizar o CMS |
| 13 | Páginas de teste e placeholder fora do índice | importante | `rastreio.py`; `sonda.py` | 410 ou `noindex` e remover dos links e do sitemap |

### Endereço e redirects

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 14 | Um único host oficial; `http`, `www`, sem `www` e `mail.` vão ao oficial em um 301 | crítico | `sonda.py`; manual: `curl -sIL` nas 4 variantes | Regra de 301 no servidor ou CDN, um salto |
| 15 | HTTP redireciona para HTTPS em um salto | crítico | `sonda.py`; `curl -sIL` | Redirect 301 de HTTP para HTTPS no servidor |
| 16 | Barra no fim de URL tratada de um jeito só | importante | `sonda.py`; `curl -sI` | 301 para a versão padrão |
| 17 | Canonical com host fixo, não o host da requisição | crítico | `sonda.py`; `rastreio.py` | Fixar o host no template ou no CMS |
| 18 | Canonical igual ao link interno e ao sitemap | importante | `rastreio.py` | Alinhar as três fontes ao mesmo endereço |
| 19 | Canonical auto-referente em páginas indexáveis | importante | `rastreio.py` | Inserir `rel=canonical` para a própria URL |
| 20 | URL inventada responde 404 de verdade (não 200 nem redirect para a home) | crítico | `sonda.py`; `curl -sI /url-inexistente` | Configurar página 404 com status 404 |
| 21 | Sem cadeias de redirect (mais de 1 salto) | importante | `rastreio.py`; `curl -sIL` | Apontar direto ao destino final |
| 22 | Sem loops de redirect | crítico | `rastreio.py` | Desfazer a regra em conflito |
| 23 | Páginas movidas têm 301 para a equivalente; sem equivalente, 410 | importante | `rastreio.py`; Search Console (404 com impressão) | Mapear antigas para novas; 410 para o resto |
| 24 | Links internos não apontam para URLs que redirecionam | importante | `rastreio.py` | Trocar pelo destino final |
| 25 | Sem 301 em massa para a home | importante | manual: amostrar redirects do `.htaccess` ou do CMS | Redirecionar para a equivalente ou 410 |
| 26 | Parâmetros de rastreio (`utm_`, `gclid`) com canonical para a URL limpa | importante | `rastreio.py`; manual: abrir URL com `?utm_source=x` | Canonical para a página sem parâmetros |

### Sitemap e robots

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 27 | `sitemap.xml` existe e abre sem erro (abra o arquivo) | crítico | `sonda.py`; manual: abrir `/sitemap.xml` | Gerar sitemap válido; checar corpo, não só o 200 |
| 28 | Sitemap só com URLs 200 e canônicas | crítico | `sonda.py`; `rastreio.py` | Remover 301, 404, noindex e duplicadas |
| 29 | Sitemap enviado no Search Console | importante | `sonda.py` (consulta o Search Console); manual: Sitemaps | Enviar o sitemap; só com confirmação do dono |
| 30 | Sitemap citado no `robots.txt` | menor | `sonda.py` | Acrescentar a linha `Sitemap:` |
| 31 | Sitemap sem placeholder (`teste`, `lorem`, `a-confirmar-*`) | importante | `sonda.py`; `rastreio.py` | Remover as URLs |
| 32 | `robots.txt` existe, responde 200 e não bloqueia o site inteiro | crítico | `sonda.py`; manual: `/robots.txt` | Remover `Disallow: /` indevido |
| 33 | `robots.txt` não bloqueia CSS, JS e imagens usados na página | importante | manual: Inspeção de URL, recursos | Liberar os diretórios de recursos |
| 34 | Não usa `robots.txt` para tirar página do índice | importante | manual: ler o robots | Usar `noindex` e deixar rastrear |
| 35 | `robots.txt` não foi substituído pela CDN sem querer | importante | `sonda.py`; manual: comparar com o do projeto | Ajustar a regra da CDN |
| 36 | Busca interna, carrinho e áreas de login fora do rastreio ou com `noindex` | importante | `rastreio.py`; manual | `noindex` e `Disallow` apropriado |

### Renderização

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 37 | Cada URL entrega HTML próprio com título, H1 e conteúdo (sem JavaScript) | crítico | `sonda.py`; `rastreio.py`; manual: `curl` e procurar o H1 | Pré-render ou SSR; HTML por rota |
| 38 | Site SPA não entrega a mesma casca em todas as rotas | crítico | `sonda.py` (casca vazia) | Prerender no build ou injeção no servidor |
| 39 | Respostas de FAQ e abas estão no HTML mesmo fechadas | importante | manual: `curl` e procurar a resposta | Montar o conteúdo no servidor |
| 40 | Links de navegação são `<a href>` rastreáveis | crítico | `rastreio.py`; manual: desativar JS | Trocar clique por link real |
| 41 | Conteúdo principal não carrega só por rolagem infinita sem URL alternativa | importante | manual: desativar JS e rolar | Paginação com URLs reais |
| 42 | Título, canonical e meta presentes no HTML inicial, não só após JS | crítico | `sonda.py` | Gerar no servidor ou no build |
| 43 | Arquivos de servidor (`.htaccess`, `robots.txt`, `sitemap.xml`) vão no build | importante | manual: conferir `public/` e o deploy | Colocá-los na pasta que vai ao ar |
| 44 | Conteúdo importante não está em imagem | importante | manual: selecionar o texto | Escrever o texto em HTML |

### Segurança e HTTPS

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 45 | Certificado HTTPS válido e dentro do prazo | crítico | manual: navegador ou `curl -vI` | Renovar; automatizar a renovação |
| 46 | Sem conteúdo misto (recursos HTTP em página HTTPS) | importante | manual: console do navegador | Trocar por HTTPS |
| 47 | CMS, temas e plugins atualizados | importante | manual: painel do CMS | Atualizar; remover o que não se usa |
| 48 | Páginas de admin e de teste sem acesso público indexável | importante | manual: `site:` + `/wp-admin`, `/teste` | `noindex` e autenticação |
| 49 | Cabeçalho `X-Robots-Tag` não bloqueia por engano | crítico | `sonda.py`; `curl -sI` | Remover o cabeçalho na produção |
| 50 | CDN ou firewall não bloqueiam Googlebot nem robôs de IA | crítico | `sonda.py` (testa user-agents) | Liberar por nome nas regras da CDN |
| 51 | Ambiente de prévia ou staging com `noindex` ou senha | crítico | manual: `site:` do subdomínio | `noindex` e proteção por senha |

### Internacional

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 52 | Com mais de um idioma: `hreflang` bidirecional e auto-referente | importante | manual: Inspeção de URL; ver internacional.md | Corrigir pares e códigos de idioma |
| 53 | Cada versão de idioma tem URL própria e conteúdo traduzido de verdade | importante | manual | Tradução revisada; não use tradução automática crua |


## Pilar Conteúdo

### On-page

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 54 | Todas as páginas têm título | crítico | `rastreio.py` | Escrever título único |
| 55 | Títulos únicos (sem duplicados) | importante | `rastreio.py` | Diferenciar pelo termo da página dona |
| 56 | Títulos até ~65 caracteres (~600 px) | menor | `rastreio.py`; manual na SERP | Encurtar; termo no começo |
| 57 | Título com o termo principal e a intenção da página | importante | manual: comparar com o mapa de buscas | Reescrever pela fórmula do tipo de página |
| 58 | Todas as páginas têm meta description única de 70 a 165 caracteres | importante | `rastreio.py` | Escrever descrição com prova e ação |
| 59 | Cada página tem exatamente um H1 | importante | `rastreio.py` | Manter um só; rebaixar o resto |
| 60 | Resposta direta de 40 a 60 palavras no topo da página | importante | manual: ler o primeiro parágrafo | Reescrever começando pela resposta |
| 61 | Slugs descritivos, sem acento e sem data | menor | `rastreio.py` | Padronizar em páginas novas |
| 62 | Imagens com alt descritivo | menor | `rastreio.py` | Descrever o que a imagem mostra |
| 63 | Imagens em formato moderno e com dimensões no HTML | importante | manual: Lighthouse ou PageSpeed | WebP ou AVIF; `width` e `height` |
| 64 | Páginas importantes não são finas (pouco texto) | importante | `rastreio.py` | Ampliar com conteúdo próprio, juntar ou `noindex` |
| 65 | Texto no idioma e no vocabulário de quem busca | importante | manual: comparar com as consultas do Search Console | Trocar o termo técnico pelo popular no título |
| 66 | Sem placeholder, lorem ou número inventado no ar | crítico | `sonda.py`; `rastreio.py`; manual: buscar `lorem`, `a confirmar` | Substituir por dado verdadeiro ou despublicar |
| 67 | Sem texto escondido ou palavra-chave repetida em excesso | importante | manual: ler a página | Reescrever em linguagem natural |
| 68 | CTA claro na página e acima da dobra no celular | importante | manual: abrir no celular | Posicionar o CTA principal no topo |
| 69 | Páginas de serviço com uma página por serviço que vende (até 5 na primeira rodada) | importante | manual: comparar com o mapa de buscas | Criar a página dona do termo de fundo de funil |

### Arquitetura e links internos

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 70 | Páginas importantes a até 3 cliques da home | importante | `rastreio.py` (profundidade) | Ligar a partir do menu, home ou pilar |
| 71 | Nenhuma página órfã importante | importante | `rastreio.py` | Ligar de pilar e guias, ou juntar e remover |
| 72 | Menu em links `<a>`, curto e com as páginas que vendem | importante | `rastreio.py`; manual | Enxugar o menu a no máximo 7 itens |
| 73 | Breadcrumb visível e marcado | menor | `schema.py`; manual | Adicionar BreadcrumbList coerente com a hierarquia |
| 74 | Cada tema tem página-pilar ligada a guias e ao serviço | importante | manual; `rastreio.py` | Criar o pilar e os links de ida e volta |
| 75 | Todo guia leva à página do serviço do tema | importante | manual; `rastreio.py` | Inserir link contextual |
| 76 | Âncoras de link interno descritivas (sem 'clique aqui') | menor | `rastreio.py` | Reescrever a âncora |
| 77 | Sem links internos para 404 ou redirect | importante | `rastreio.py` | Trocar pelo destino final |
| 78 | Páginas da zona de ataque (8 a 20) recebem links internos de páginas fortes | importante | `oportunidades.py`; `rastreio.py` | Acrescentar links com âncora do termo |
| 79 | Paginação com URLs reais e links entre páginas | importante | `rastreio.py` | Criar URLs e links `<a>` |
| 80 | Facetas e filtros sem explosão de URLs indexáveis | importante | `rastreio.py`; Search Console | `noindex` ou canonical nas combinações |
| 81 | Links externos do site (saída) apontam para fontes confiáveis e funcionam | menor | `rastreio.py` | Trocar ou remover links quebrados |

### Qualidade e E-E-A-T

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 82 | Cada artigo tem autor identificado e data de publicação e atualização | importante | manual | Incluir autor, bio e datas reais |
| 83 | Página 'Sobre' com quem é a empresa, equipe e registro | importante | manual | Criar ou ampliar com dados verificáveis |
| 84 | Contato com telefone, e-mail, endereço e horário reais | crítico | manual | Publicar os dados; igualar ao Perfil do Google |
| 85 | Política de privacidade e termos disponíveis | menor | manual | Criar as páginas |
| 86 | Conteúdo YMYL revisado por profissional com nome e registro visíveis | crítico | manual | Validar antes de publicar; despublicar o que não foi |
| 87 | Números e normas com fonte e data | importante | manual: amostrar 10 páginas | Acrescentar fonte ou remover o número |
| 88 | Experiência real demonstrada (fotos próprias, casos, passo a passo) | importante | manual | Acrescentar material do cliente |
| 89 | Sem superlativo sem prova ('o melhor', 'o maior') | importante | manual: buscar nas páginas; ver promessas.md | Provar ou reescrever |
| 90 | Sem promessa de posição, prazo de indexação ou venda | crítico | manual; ver promessas.md | Reescrever para entrega e medição |
| 91 | Conteúdo escrito com IA tem fonte própria e revisão humana | importante | manual; ver conteudo-com-ia-e-eeat.md | Reescrever com matéria-prima do cliente |
| 92 | Sem texto modular repetido (só troca de cidade ou nome) | crítico | `rastreio.py`; manual: busca por trechos entre aspas | Reescrever com dado específico ou juntar |
| 93 | Páginas de cidade só onde há busca medida e atendimento real | crítico | `oportunidades.py`; manual | Podar com medição prévia; ver lei 3 |
| 94 | Páginas de depoimento e avaliações são reais e autorizadas | importante | manual | Remover as não verificáveis |
| 95 | Conteúdo atualizado: guias com preço, lei ou ano vencidos revisados | menor | `oportunidades.py` (decaimento); manual | Atualizar com dado novo, não só a data |

### Duplicação e canibalização

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 96 | Uma página dona por termo principal | crítico | `oportunidades.py` (canibalização) | Juntar ou diferenciar; 301 da perdedora |
| 97 | Sem títulos e H1 duplicados entre páginas | importante | `rastreio.py` | Reescrever cada um |
| 98 | Sem descrições duplicadas | menor | `rastreio.py` | Escrever descrição única |
| 99 | Sem conteúdo duplicado entre domínios irmãos | importante | manual: busca por trechos; `rastreio.py` | Texto único em cada site |
| 100 | Mesma consulta não aparece com 2 URLs alternando no Search Console | importante | `oportunidades.py` | Consolidar na página dona e ajustar links |
| 101 | Termos de rede de sites (mesmo modelo de título) testados antes de reescrever em massa | importante | `oportunidades.py`; manual | Testar em 3 sites e medir 28 dias |


## Pilar Velocidade

### Velocidade e experiência

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 102 | LCP no celular medido antes de mexer em layout | importante | manual: PageSpeed Insights e relatório Experiência de página | Registrar a linha de base |
| 103 | LCP no celular até 2,5 s | importante | manual: PageSpeed Insights (dados de campo) | Otimizar a imagem principal e o servidor |
| 104 | INP até 200 ms | importante | manual: PageSpeed Insights | Reduzir JavaScript pesado |
| 105 | CLS até 0,1 | importante | manual: PageSpeed Insights | Definir dimensões de imagem e de anúncio |
| 106 | Imagens comprimidas e em tamanho adequado | importante | manual: Lighthouse | Converter para WebP ou AVIF e redimensionar |
| 107 | Sem vídeo pesado no topo | importante | manual: aba Rede do navegador | Trocar por imagem; carregar vídeo no clique |
| 108 | HTML sem cache longo; JS e CSS com hash e `Cache-Control` de 1 ano | importante | `sonda.py` | Configurar cabeçalhos no servidor |
| 109 | Compressão (gzip ou brotli) ativa | importante | manual: `curl -sI -H 'Accept-Encoding: br'` | Ativar no servidor |
| 110 | Scripts de terceiros (chat, pixels, mapas) carregados sem bloquear | importante | manual: PageSpeed | Adiar ou remover |
| 111 | Tempo de resposta do servidor (TTFB) baixo | importante | manual: PageSpeed | Cache de página, hospedagem melhor ou CDN |
| 112 | Site responsivo e usável no celular (toque, texto legível) | crítico | manual: abrir no celular | Corrigir layout e tamanho de botão |


## Pilar IA/GEO

### Robôs de IA

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 113 | `robots.txt` libera GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, Claude-SearchBot, PerplexityBot, Google-Extended, Applebot-Extended | crítico | `sonda.py` | Liberar por nome; decisão do dono sobre treino |
| 114 | CDN e firewall deixam os robôs de IA passarem (sem 403) | crítico | `sonda.py` | Liberar o user-agent na CDN |
| 115 | `.htaccess` não redireciona robô de IA (302 em ClaudeBot, por exemplo) | crítico | `sonda.py`; manual: `curl -A ClaudeBot` | Remover a regra antiga |
| 116 | Conteúdo servido aos robôs de IA igual ao dos usuários | importante | `sonda.py`; manual: `curl -A GPTBot` | Remover cloaking e bloqueio por JS |

### Entidade

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 117 | Nome, descrição curta e bio do fundador iguais em todo lugar | importante | manual: comparar site, perfil, redes | Padronizar o texto |
| 118 | Organization ou LocalBusiness com `@id` fixo e `sameAs` | importante | `schema.py` | Gerar e validar o JSON-LD |
| 119 | Página 'Sobre' e página do fundador existem e são citáveis | importante | manual | Criar com dados verificáveis |
| 120 | Busca pelo nome da marca mostra o site e o Perfil, sem ruído de homônimo | importante | manual: buscar a marca e `AI Overview` | Reforçar a entidade e a página do fundador |

### Citabilidade

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 121 | Páginas-chave têm blocos de 40 a 60 palavras que respondem uma pergunta completa | importante | manual; ver on-page.md | Reescrever o começo de cada seção |
| 122 | Cada página cobre as perguntas vizinhas do tema (consultas longas) | importante | manual: 'As pessoas também perguntam' | Acrescentar H2 de pergunta |
| 123 | Números com fonte e data (dado externo marcado) | importante | manual | Citar a fonte |
| 124 | Schema coerente com o texto visível | importante | `schema.py` | Corrigir o JSON-LD |
| 125 | Conteúdo importante legível sem JavaScript | crítico | `sonda.py`; `rastreio.py` | Pré-render ou SSR |
| 126 | Páginas de preço e serviço com informação suficiente para uma IA responder | importante | manual | Incluir faixa de preço, prazo, área e processo |

### Medição de GEO

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 127 | 5 perguntas fixas definidas e congeladas | importante | `geo.py`; ver geo.md | Escolher as perguntas e nunca trocar |
| 128 | Cada pergunta feita 3 vezes por mecanismo em cada medição | importante | `geo.py` | Repetir e registrar as 3 |
| 129 | Registro com data, motor, marca citada, posição, concorrentes e página | importante | `geo.py` | Preencher a planilha de registro |
| 130 | Linha de base (dia 0) registrada antes das mudanças | importante | `geo.py` | Medir antes de editar |
| 131 | Search Console: desempenho nas respostas de IA do Google conferido (AI Mode junto da busca web) | menor | manual: Search Console, Desempenho | Anotar no relatório mensal |
| 132 | Buscas pela marca acompanhadas no Search Console | menor | `oportunidades.py`; manual | Registrar a tendência |
| 133 | AI Overview para os termos principais observado (resumo, fontes citadas) | importante | manual: busca anônima | Registrar quais páginas são citadas |


## Pilar Autoridade

### Perfil do Google

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 134 | Perfil da Empresa criado e verificado | crítico | manual: business.google.com | Verificar (às vezes por vídeo) |
| 135 | Categoria principal exata do serviço que mais vende | crítico | manual | Trocar para a categoria correta |
| 136 | Nome igual ao registro, sem palavra-chave | crítico | manual | Remover a palavra-chave (risco de suspensão) |
| 137 | Telefone e site iguais aos do site | crítico | manual | Corrigir no perfil |
| 138 | Descrição, serviços e área atendida preenchidos | importante | manual | Preencher com dados reais |
| 139 | Horário real (em branco para quem atende só com hora marcada) | importante | manual | Ajustar |
| 140 | Fotos reais e recentes (fachada, equipe, trabalho) | importante | manual | Subir fotos do cliente |
| 141 | Sem endereço real, sem perfil com endereço fictício | crítico | manual | Perfil de área de atendimento ou sem perfil |
| 142 | Link do perfil no site (`hasMap`, `sameAs`) | menor | `schema.py` | Acrescentar ao schema |

### NAP e avaliações

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 143 | NAP idêntico no site, perfil, redes e diretórios | importante | manual: comparar fontes | Padronizar |
| 144 | Pedido de avaliações iniciado, com mensagem pronta | importante | manual | Cliente envia a clientes reais |
| 145 | Nenhuma avaliação comprada ou escrita por terceiros | crítico | manual | Nunca; remover o que for suspeito |
| 146 | Toda avaliação respondida, inclusive as negativas | importante | manual | Responder em até 48 h |
| 147 | Nota e número de avaliações comparados aos 3 concorrentes do mapa | importante | manual | Registrar na planilha de concorrência |
| 148 | Posição no mapa para 2 a 3 termos locais medida | importante | manual: busca em janela anônima, com cidade | Registrar com data e print |

### Menções e links

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 149 | Perfil de backlinks revisado (quem aponta e com qual âncora) | menor | manual: Search Console, Links | Listar origem e âncora |
| 150 | Âncoras com a marca, não com palavra-chave | importante | manual: Search Console, Links | Variar para marca e URL |
| 151 | Nenhuma compra de link, PBN ou troca em massa | crítico | manual | Parar; avaliar remoção |
| 152 | Sites da mesma rede não se ligam entre si | importante | manual | Remover ligações cruzadas |
| 153 | No máximo 5 links seguidos em 60 dias para o mesmo destino | importante | manual | Respeitar o limite (local-e-autoridade.md) |
| 154 | Menções de marca na imprensa e em parceiros mapeadas | menor | manual: busca da marca, últimas notícias | Plano de menções reais |
| 155 | Associações e entidades do setor listadas com link e NAP | menor | manual | Cadastrar em que a empresa é membro |
| 156 | Sem conteúdo próprio em site de terceiros só para herdar força (site reputation abuse) | importante | manual | Evitar; usar com `nofollow` e rótulo se existir |
| 157 | Disavow só diante de ação manual | menor | manual: Search Console, Ações manuais | Não enviar sem ação |


## Pilar Medição

### Search Console, GA4 e conversões

| # | Item | Gravidade | Como verificar | Correção |
|---|---|---|---|---|
| 158 | Search Console funcionando com 16 meses de dados lidos | crítico | `gsc.py inicio`; `oportunidades.py` | Dar acesso; ler antes de diagnosticar |
| 159 | Zona de ataque (posições 8 a 20) listada | importante | `oportunidades.py` | Ordenar por impressão e atacar |
| 160 | Canibalização identificada | importante | `oportunidades.py` | Consolidar |
| 161 | Decaimento e consultas em alta identificados | menor | `oportunidades.py` | Atualizar o que decai; reforçar o que sobe |
| 162 | Marca x não-marca separados nos cliques | importante | `oportunidades.py`; Search Console | Reportar os dois separadamente |
| 163 | GA4 instalado e recebendo dados (por GTM) | crítico | manual: GA4 em tempo real | Instalar tag; testar com modo de depuração |
| 164 | Eventos-chave configurados: `generate_lead`, `whatsapp_click`, `cta_click` | crítico | manual: GA4, Eventos | Criar e marcar como evento-chave |
| 165 | `generate_lead` só dispara quando o lead é salvo | importante | manual: enviar um teste | Disparar após o sucesso do envio |
| 166 | Eventos-chave chegam do orgânico (sessões orgânicas com conversão) | crítico | manual: GA4, Aquisição | Corrigir marcação antes de prometer qualquer coisa |
| 167 | Origem do lead registrada (UTM, gclid, orgânico) | importante | manual | Guardar origem no formulário e no CRM |
| 168 | Relatório mensal com cliques, impressões e contatos por origem | importante | manual | Usar o modelo de relatório de 30 dias |
| 169 | Número no relatório com fonte e período | importante | manual | Anotar fonte, data e janela |
| 170 | Meta de CTR medida em 28 dias contra os 28 anteriores | menor | `oportunidades.py` | Comparar janelas iguais |

## Itens que nenhum script verifica

Faça à mão, com evidência datada.

- [ ] **Perfil do Google**: completo, verificado, categoria certa, avaliações respondidas, posição no mapa para os termos locais.
- [ ] **Intenção da SERP**: o tipo de resultado dominante é o da sua página (ver [pesquisa-de-palavras.md](../references/pesquisa-de-palavras.md)).
- [ ] **AI Overview e AI Mode**: o resumo de IA aparece para os termos principais? Quais páginas ele cita?
- [ ] **Concorrência**: quem aparece, com que tipo de página e o que tem que o site não tem.
- [ ] **Qualidade real do texto**: leia 10 páginas em voz alta. Têm fonte própria, autor, resposta direta, dado verdadeiro? Soam como o profissional?
- [ ] **Aderência ao negócio**: o site traz o tipo de visita que vira lead, não só visita.
- [ ] **Promessas**: o texto público não promete posição, prazo de indexação, venda nem resposta de IA ([promessas.md](../references/promessas.md)).
- [ ] **Autorização**: logo, depoimento, caso e número de cliente têm autorização por escrito.

## Resumo

| Pilar | Itens |
|---|---|
| Técnico | 53 |
| Conteúdo | 48 |
| Velocidade | 11 |
| IA/GEO | 21 |
| Autoridade | 24 |
| Medição | 13 |
| **Total** | **170** |
