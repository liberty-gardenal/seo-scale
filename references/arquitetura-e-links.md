# Arquitetura e links

Use ao desenhar ou reorganizar o site, ao tratar páginas órfãs ou profundas, e ao decidir se vale buscar links de fora. Regras de risco de links externos: [local-e-autoridade.md](local-e-autoridade.md).

## Arquitetura plana

- **Toda página que importa a até 3 cliques da home.** Por que: o robô e o usuário chegam com poucos saltos, e as páginas mais perto da home recebem mais autoridade interna. Como verificar: `scripts/rastreio.py` mostra a profundidade de cada URL.
- URLs que vendem a 1 ou 2 cliques; guias a 2 ou 3.
- A estrutura de pastas da URL acompanha a hierarquia: `/servicos/piso-vinilico/`.
- Não crie níveis só por organização interna.

## Silos e hubs

Agrupe por tema, não por data ou autor.

| Peça | Papel | Liga a |
|---|---|---|
| Página-pilar (hub) | Visão geral do tema, dona do termo amplo | Todos os guias do tema e o serviço |
| Guias (raios) | Respondem perguntas específicas | Pilar, serviço e 2 a 3 guias irmãos |
| Página de serviço | Dona do termo comercial | Pilar, casos e contato |

- [ ] Pilar ↔ guias ↔ serviço: ida e volta, com âncora descritiva.
- [ ] Todo guia tem link para a página de serviço do tema (o guia traz a visita, o serviço converte).
- [ ] Links entre silos só quando o assunto realmente liga. Por que: mistura dilui o tema.
- [ ] Cada tema tem uma página-pilar. Sem pilar, o tema fica solto e canibaliza.

## Menu, rodapé e breadcrumb

- [ ] Menu principal: no máximo 7 itens, só páginas que vendem e as de confiança (sobre, contato).
- [ ] Menu em HTML de link (`<a href>`), nunca só JavaScript ou clique sem URL.
- [ ] Rodapé: serviços principais, contato, políticas e áreas atendidas reais. Não faça rodapé com 100 links de cidade (já pesou como padrão de spam).
- [ ] Breadcrumb visível e marcado com BreadcrumbList (ver [dados-estruturados.md](dados-estruturados.md)); reflete a hierarquia real.
- [ ] Links do menu e do rodapé repetem em todas as páginas; não dependem deles para os links importantes. Link no corpo vale mais.

## Links contextuais

- Dentro do texto, com âncora que descreve o destino.
- Varie a âncora de forma natural, sem repetir a mesma frase exata em dezenas de links.
- Um link por assunto por seção; não repita o mesmo destino no mesmo parágrafo.
- Aponte para a **página dona** do termo, nunca para uma das páginas concorrentes.

## Distribuição de autoridade interna

- Páginas com muitos links de entrada (home, pilares) passam força. Use-as para empurrar páginas na zona de ataque (posições 8 a 20).
- Rode `scripts/oportunidades.py`, pegue as páginas de zona de ataque e acrescente links de páginas fortes para elas, com âncora do termo.
- Remova links para páginas que você não quer ranquear (agradecimento, obrigado, política antiga).
- Não use `nofollow` interno para "guardar" autoridade. Não funciona como se imagina e atrapalha o rastreio.

## Páginas órfãs

Página sem nenhum link interno. O robô a encontra só por sitemap, e o usuário nunca chega.

- [ ] Rode `scripts/rastreio.py`: lista as órfãs (está no sitemap, sem link de entrada).
- [ ] Para cada órfã: se importa, ligue do pilar e de 2 guias; se não importa, junte (301) ou remova (410).
- [ ] Ao publicar página nova, ligue de pelo menos 2 páginas existentes no mesmo dia.

## Profundidade

- [ ] Nada importante a mais de 3 cliques.
- [ ] Páginas profundas só por paginação ou filtro ficam fora do índice se não tiverem valor.
- [ ] Como verificar: coluna de profundidade do `scripts/rastreio.py`; ordene do maior para o menor.

## Paginação, facetas e taxonomias finas

| Caso | Regra | Por que |
|---|---|---|
| Paginação (`?pagina=2` ou `/pagina/2/`) | Cada página com URL própria, canonical para si mesma, link `<a>` entre páginas. Não canonicalize tudo para a página 1 | Os itens das páginas seguintes precisam ser alcançáveis |
| Filtros e facetas | Só indexe combinação com busca real e conteúdo; as demais com `noindex` ou canonical para a página limpa | Combinações infinitas gastam rastreio e canibalizam |
| Busca interna | `noindex` e `Disallow` em `/busca` | Páginas sem valor e infinitas |
| Tags | Se tem 1 a 2 posts, é página fina. Junte, `noindex` ou remova | Taxonomia fina vira conteúdo duplicado |
| Arquivo por data/autor | `noindex` se não tem tráfego | Duplica listagens |
| Parâmetros de rastreio (`utm_`) | Canonical para a página limpa | Evita duplicata |

- [ ] Liste as tags com menos de 3 posts: `scripts/rastreio.py` marca páginas finas.
- [ ] Meça no Search Console antes de desindexar (ver [conteudo-com-ia-e-eeat.md](conteudo-com-ia-e-eeat.md)).
- Detalhes de indexação e robots: [indexacao.md](indexacao.md). Lojas: [ecommerce.md](ecommerce.md).

## Como achar tudo com `scripts/rastreio.py`

| Procure | O que fazer |
|---|---|
| Profundidade 4 ou mais | Ligar da home, do pilar ou do menu |
| Órfãs | Ligar, juntar ou remover |
| Páginas finas (pouco texto) | Ampliar, juntar ou `noindex` |
| Links para 404 e redirects | Trocar pelo destino final |
| Títulos e H1 duplicados | Cada um com o termo da sua página dona |
| Âncoras "clique aqui" | Reescrever |

Nova rodada a cada mudança grande e todo trimestre. Salve em `seo/medicoes/<data>/`.

## Links externos e backlinks

Links de fora são sinal de que terceiros confiam. Peso maior vem de menção real da marca (dado externo: menções correlacionam mais com presença em IA que backlinks; ver [geo.md](geo.md)).

### O que vale

- [ ] **Menção de marca** em matéria, estudo ou lista do setor, com ou sem link.
- [ ] **Imprensa local e regional**: notícias, entrevistas, reportagens com dados seus.
- [ ] **Parceiros reais**: fornecedores, clientes que autorizam, empresas que se complementam.
- [ ] **Associações, sindicatos, câmaras e conselhos** em que a empresa é membro.
- [ ] **Diretórios setoriais reais**, que o público do setor consulta, com NAP igual ao do site.
- [ ] **Conteúdo que merece link**: dado próprio, pesquisa, ferramenta, guia de referência.
- [ ] Universidade ou evento onde a empresa palestrou ou patrocinou de verdade.

### O que não vale

| Prática | Por que evitar |
|---|---|
| PBN (rede de sites feita para linkar) | Violação das políticas de spam; risco de ação manual |
| Compra de links | Idem; o Google pede para não vender nem comprar link que passa autoridade |
| Troca em massa de links | Padrão de manipulação |
| Comentário e fórum com link automático | Sem valor e arriscado |
| Diretório genérico em massa | Nenhum público |
| Âncora exata de palavra-chave repetida | Padrão não natural |
| Sites da mesma rede se ligando | Pesam quase como uma fonte só (ver [local-e-autoridade.md](local-e-autoridade.md)) |
| "Site reputation abuse": publicar seu conteúdo em site de terceiros só para herdar a força dele | Política de março de 2024 |
| Domínio expirado comprado para herdar autoridade ("expired domain abuse") | Política de março de 2024 |

### Regras já existentes (não contradiga)

As de [local-e-autoridade.md](local-e-autoridade.md) valem: âncora com a marca, no máximo 5 links seguidos em 60 dias para o mesmo destino, texto único em cada site, gatilho de recuo em ação manual ou queda brusca. Esta página não as altera.

### Disavow

- Use o arquivo de desautorização **somente** diante de ação manual por links não naturais (relatório "Ações manuais" no Search Console) ou de compra de links que você mesmo fez e não consegue remover.
- Link estranho que você não criou: ignore. O Google já os ignora na maioria dos casos.
- Antes: tente pedir a remoção ao site. Registre o pedido.
- Como verificar: Search Console, Ações manuais. Sem ação, sem disavow.

## Checklist

- [ ] Páginas importantes a até 3 cliques.
- [ ] Cada tema com pilar, guias e serviço ligados em ida e volta.
- [ ] Menu curto, rodapé sem lista de cidades, breadcrumb marcado.
- [ ] Zero órfãs importantes; zero link para 404.
- [ ] Facetas, busca interna e tags finas fora do índice.
- [ ] Plano de menções reais (imprensa, parceiros, associações) em vez de compra.
- [ ] Nenhum disavow sem ação manual.
