# E-commerce

Use em lojas virtuais (WooCommerce, Shopify, Nuvemshop, Tray, VTEX, sob medida). Complementa [on-page.md](on-page.md), [arquitetura-e-links.md](arquitetura-e-links.md) e [dados-estruturados.md](dados-estruturados.md).

## Categoria é a dona do termo comercial

Quem busca "tênis de corrida masculino" quer ver opções, não um produto. Por que: a SERP desses termos é de listagens. Como verificar: busque o termo; se os resultados são categorias, a categoria é a página dona.

- [ ] Uma categoria por termo comercial com busca ([pesquisa-de-palavras.md](pesquisa-de-palavras.md)).
- [ ] Título: `categoria + atributo + quantos` (ex.: "Tênis de corrida masculino: 48 modelos").
- [ ] H1 igual ao tema; texto de **150 a 300 palavras** com resposta direta e critérios de escolha. Pode ficar acima ou abaixo dos produtos, sem empurrar os produtos para fora da tela.
- [ ] Texto exclusivo por categoria. Sem texto do fabricante repetido.
- [ ] Subcategorias ligadas à categoria pai e à home.
- [ ] Breadcrumb em todas as páginas de categoria e produto.

## Produto

| Elemento | Regra | Por que |
|---|---|---|
| Título | `produto + modelo + atributo principal`, com a marca quando é o que se busca | Casa com a busca de compra |
| Descrição | **Única**: não copie a do fabricante | Descrição copiada compete com dezenas de lojas |
| Conteúdo | Medidas, material, compatibilidade, uso, o que vem na caixa, prazo | Responde a dúvida que trava a compra |
| Imagens | Fotos próprias, vários ângulos, alt descritivo, WebP | Prova e velocidade |
| Preço e disponibilidade | Em HTML, iguais ao schema e ao feed | O Google compara com a página |
| Avaliações | **Reais**, de compradores, com moderação sem apagar as negativas | Avaliação falsa quebra confiança e política |
| Dados estruturados | Product e Offer (`price`, `priceCurrency`, `availability`), `aggregateRating` só com avaliações reais visíveis | Ver [dados-estruturados.md](dados-estruturados.md) |
| Identificadores | SKU, GTIN e marca quando existirem | Ligam a página ao feed |
| Perguntas | Bloco de perguntas e respostas reais | Também serve às IAs |

- [ ] Preço e estoque do schema batem com a página e o feed. Como verificar: Teste de Rich Results e Merchant Center.
- [ ] Nenhum placeholder de preço ("R$ 0,00") no ar.
- [ ] Política de troca, frete e prazo acessível na página.

## Facetas e filtros

Filtros geram URLs sem fim (cor, tamanho, preço, ordem). Por que: gastam rastreio e duplicam conteúdo.

| Tipo de filtro | Tratamento |
|---|---|
| Combinação com busca real e conteúdo (ex.: "tênis preto de corrida") | Pode ter página própria indexável, com título e texto próprios |
| Ordenação, preço, tamanho, vários filtros juntos | `noindex` ou canonical para a categoria limpa |
| Parâmetros inúteis (`?sessao=`, `?utm_`) | Canonical para a página limpa; bloqueie no `robots.txt` só quando for muita URL e sem links |
| Filtro vazio | `noindex` e 404 se não houver produto |

- Não use `robots.txt` para tirar do índice: bloqueada, a página pode ficar indexada sem conteúdo. Use `noindex` e deixe rastrear. Detalhes em [indexacao.md](indexacao.md).
- [ ] Como verificar: `scripts/rastreio.py` mostra URLs com parâmetro; o Search Console lista "Duplicada, o Google escolheu outra canonical".

## Variações

- [ ] Cor e tamanho do mesmo produto na **mesma URL** (seletor), com um único canonical, quando o texto é o mesmo.
- [ ] URL própria por variação só se a busca é distinta (ex.: "geladeira inox" e "geladeira branca" com páginas e fotos diferentes).
- [ ] Imagem e estoque mudam ao trocar a variação.
- [ ] Schema com `offers` por variação ou `ProductGroup`, sem inventar.

## Produto esgotado ou descontinuado

| Situação | Ação |
|---|---|
| Volta ao estoque | Manter a página, "indisponível" com aviso de reposição e `availability` correta |
| Descontinuado, com similar | **301** para o similar mais próximo (mesma categoria, mesma função) |
| Descontinuado, sem similar | **410**, ou 301 para a categoria se houver link e tráfego |
| Sazonal | Manter a página e atualizar ano e disponibilidade |

- Nunca 301 para a home ou para algo sem relação. Vira soft 404.
- Meça antes: se a página tem links e tráfego, o redirecionamento é para o mais próximo possível.

## Paginação

- [ ] URL própria por página, `<a href>` entre elas, canonical para si mesma.
- [ ] "Ver mais" com JavaScript precisa ter links alcançáveis para as páginas seguintes.
- [ ] Título e H1 iguais à página 1, com "página 2" onde possível.
- [ ] Páginas profundas de listagem com 1 produto ou vazias: `noindex`.

## Merchant Center e listagens gratuitas

- [ ] Conta no Google Merchant Center verificada, com o site e o domínio reivindicados.
- [ ] **Listagens gratuitas** ativadas: os produtos podem aparecer na aba Shopping sem anúncio.
- [ ] Feed: título, descrição, preço, disponibilidade, GTIN, marca e imagem iguais à página.
- [ ] Política de devolução e frete cadastradas.
- [ ] Revise os diagnósticos do Merchant Center toda semana: produto reprovado não aparece.
- [ ] Preço da página, do schema e do feed iguais. Divergência reprova.

## Conteúdo de apoio

- Guias de compra ("como escolher X") ligados à categoria dona. Respondem à busca informacional e levam o leitor à loja.
- Comparativos entre modelos, com tabela.
- Páginas de marca (um guia por marca com a lista de produtos) quando há busca.
- Cada guia linka para a categoria e o produto relevantes; a categoria linka de volta.
- Siga [conteudo-com-ia-e-eeat.md](conteudo-com-ia-e-eeat.md): sem texto modular trocando só o nome do produto.

## Busca interna

- [ ] Páginas de resultado de busca interna com `noindex` e fora do `sitemap`.
- [ ] `Disallow` em `/busca` só depois de ter `noindex` aplicado e as URLs saírem do índice.
- [ ] Use os termos da busca interna como fonte de ideias de categoria e conteúdo (o cliente diz o que não achou).
- [ ] Busca sem resultado: sugira categorias, não gere página indexável.

## Velocidade de listagem

Categorias têm muitas imagens. Por que: o LCP no celular decide a experiência. Detalhes em [velocidade.md](velocidade.md).

- [ ] Imagens em WebP ou AVIF, tamanho adequado, com `width` e `height`.
- [ ] Primeira imagem sem lazy; as demais com lazy.
- [ ] Scripts de terceiros (chat, avaliações, pixels) carregados depois.
- [ ] Meça LCP no celular antes de mexer em layout.

## Checklist rápido

- [ ] Categorias donas dos termos comerciais, com texto único.
- [ ] Produtos com descrição própria e schema Product/Offer coerente.
- [ ] Facetas e busca interna fora do índice.
- [ ] Política para esgotado definida: manter, 301 ou 410.
- [ ] Merchant Center ativo e sem divergência de preço.
- [ ] LCP de listagem medido no celular.
