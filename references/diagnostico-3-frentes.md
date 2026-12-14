# Diagnóstico em três frentes paralelas

As três frentes são independentes e rodam ao mesmo tempo, cada uma como subagente de **leitura** (nenhuma altera o site). Depois você junta, cruza e escreve o plano. Tudo na pasta de saída do projeto (padrão `<projeto>/seo/`; crie se não existir). Antes, leia o que o projeto tem sobre o cliente e confirme qual conta (Search Console, GA4) é dele.

Brief mínimo de cada subagente: cliente e domínio, pasta de saída, "somente leitura", o que entregar, e a regra de marcar fato visto [F] e inferência [I].

## (a) Search Console + GA4 → `01-search-console.md`

- `python3 scripts/gsc.py puxar sc-domain:<dominio> --saida <pasta>/medicoes/<AAAA-MM-DD> --marca <termos>` e, para brutos por página e consulta, as chamadas de `searchAnalytics` (dimensões query, page, device, country, date; 16 meses e 90 dias).
- Entrega: totais e tendência por mês (e desde quando existem dados), marca x não-marca (o Search Console oculta consultas anônimas: diga quantos cliques ficam de fora), zona de ataque (posições 8 a 20), primeira página com CTR baixo (lei 7: olhar a tela de resultados antes de culpar o título; amostra pequena não prova), canibalização, páginas com impressão e zero clique, páginas com impressão fora do sitemap, hosts www/http com impressão, sitemaps enviados (lista vazia = nunca enviado), inspeção de URL das principais.
- GA4 (propriedade do cliente): sessões por canal, landings do orgânico, **eventos-chave no orgânico**. Zero evento-chave = medição de lead é a primeira pendência.
- Termine com "Top 10 oportunidades" ordenadas por impacto e "Limitações" (janela curta, volume baixo).

## (b) Auditoria técnica com rastreio → `02-auditoria-tecnica.md`

- `python3 scripts/seo_scale.py auditar https://<dominio> --pasta <pasta>`: roda a sonda, o rastreio de todas as URLs do sitemap e das linkadas (HTML bruto sem JavaScript, com pausa), o schema e a velocidade, e grava tudo em `medicoes/<data>/` com `00-auditoria.md` e `backlog.csv`. O `02-auditoria-tecnica.md` parte desse relatório e acrescenta o que exige olho humano (servidor/CDN, origem do código, placeholders de conteúdo).
- Entrega: tabela por gravidade (Crítico, Importante, Menor) com a evidência; hosts, redirects, canonical, 404, robots, sitemap (200 em todas?), placeholders e páginas de teste, schema, cache de estáticos, servidor/CDN e bots de IA, páginas finas, órfãs. Inclua "o que está bem".
- **Backup antes de qualquer proposta**: copie `.htaccess`, `robots.txt`, `sitemap.xml` e listagens para `<projeto>/_backup-seo-<data>/`. Proposta de `.htaccess` fica em arquivo, **não aplicada**; a aplicação segue [producao.md](producao.md).

## (c) Concorrência, presença local e marca → `03-concorrencia-local-ia.md`

- Quem aparece para 6 a 10 termos de fundo de funil (cidade incluída), tipo dominante (artigo, diretório, serviço), se o cliente aparece; Perfil da Empresa no Google (nota, avaliações, categoria, NAP); diretórios; ruído de marca (outras empresas com nome parecido); perguntas fixas às IAs (3 repetições por mecanismo, [geo.md](geo.md)); intenção de busca dos termos (o termo pode pertencer a outro assunto).
- **Declare os limites**: WebSearch não é a SERP do Google; não mostra posição real, mapa nem AI Overview. Posição real vem do Search Console ou de print datado. Marque [F] fato visto e [I] inferência.

## Depois das três

| Arquivo | Conteúdo |
|---|---|
| `04-mudancas-aplicadas.md` | cada mudança em produção: o que, quando, backup, como verificar, como reverter, resultado |
| `05-plano-de-conteudo-e-autoridade.md` | plano de conteúdo ([conteudo.md](conteudo.md)), Perfil do Google, avaliações, menções ([local-e-autoridade.md](local-e-autoridade.md)) |
| `medicoes/<AAAA-MM-DD>/` | brutos do Search Console e GA4 (JSON/CSV), `rastreio.csv`, `sonda-antes.json`, proposta de `.htaccess` |

Nova medição = nova pasta com a data; nunca sobrescreva a anterior. Registre o caso em `seo/06-caso.md`, no projeto, com "Antes" medido e o bloco "Depois" vazio para 30 e 90 dias. Em [casos.md](casos.md), que é público, entra só a versão generalizada.
