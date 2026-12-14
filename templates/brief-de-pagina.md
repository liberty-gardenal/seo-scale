# Brief de página

Use antes de escrever ou reescrever uma página. Preencha tudo antes de pedir texto a uma pessoa ou a uma IA. Um brief por página. Salve em `<projeto>/seo/briefs/<slug>.md`.

## 1. Identificação

| Campo | Preencha |
|---|---|
| URL (nova ou existente) | |
| Tipo de página | serviço / guia / comparativo / categoria / produto / cidade / sobre |
| Responsável pelo texto | |
| Validador (obrigatório se YMYL) | nome e registro profissional |
| Prazo | |

## 2. Termo e intenção

| Campo | Preencha |
|---|---|
| Termo principal | |
| Termos secundários (3 a 8) | |
| Intenção | informacional / comercial / transacional / navegacional / local |
| Fonte e data do volume | Search Console, Keyword Planner ou "n/d" |
| Confirmada na SERP? | sim (tipo de resultado dominante: ...) / não |

- [ ] A SERP mostra o mesmo tipo de página que vou criar. Se não, revise o tipo ou o termo ([pesquisa-de-palavras.md](../references/pesquisa-de-palavras.md)).
- [ ] O termo não está tomado por outro assunto.

## 3. Quem já ranqueia

| Posição | URL | Tipo | O que tem | O que falta |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |
| 5 | | | | |

Resumo: o que a minha página precisa ter para ser a melhor resposta (prova própria, tabela, caso, preço, foto, ferramenta).

## 4. Página dona e links

- **Esta página é a dona do termo?** sim / não. Se não, qual é: ______.
- Nenhuma outra página do site disputa o termo? Conferido em `scripts/oportunidades.py` (canibalização): sim / não.

| Direção | Página | Âncora sugerida |
|---|---|---|
| Recebe link de | (pilar, 2 guias, menu) | |
| Recebe link de | | |
| Leva link para | página de serviço do tema | |
| Leva link para | guia irmão | |

## 5. Título e descrição propostos

| Campo | Proposta | Tamanho |
|---|---|---|
| Título (até ~65 caracteres, ~600 px) | | |
| Descrição (70 a 165) | | |
| Slug | | |
| H1 | | |

Fórmulas por tipo em [on-page.md](../references/on-page.md).

## 6. Estrutura

| H2 (pergunta quando couber) | Resposta direta (40 a 60 palavras) | Prova ou dado | Fonte |
|---|---|---|---|
| | | | |
| | | | |
| | | | |
| | | | |

- **Resposta direta do topo (40 a 60 palavras):**

  _escreva aqui_

- Perguntas vizinhas que a página precisa cobrir (a consulta longa vira várias): ______.
- Tabelas e listas previstas: ______.
- Tamanho esperado: o que a pergunta exigir. Sem contagem fixa de palavras.

## 7. Provas, dados e matéria-prima própria

| Item | Origem | Fonte e data | Autorizado? |
|---|---|---|---|
| Caso real | | | |
| Número do cliente | | | |
| Fotos reais | | | |
| Fala do profissional | | | |
| Dado externo (marcar "dado externo") | | | |

- [ ] Existe pelo menos 1 elemento que só este cliente tem.
- [ ] Nenhum número sem fonte, nenhum superlativo sem prova.

## 8. Chamada para ação e medição

| Campo | Preencha |
|---|---|
| CTA principal | (ex.: WhatsApp, orçamento, ligar) |
| Onde aparece | topo, meio, fim |
| Evento medido | `whatsapp_click`, `generate_lead`, `cta_click` |
| Origem registrada | UTM / orgânico por página no GA4 |

## 9. Dados estruturados

| Tipo | Obrigatório? | Observação |
|---|---|---|
| Organization / LocalBusiness | via `@id` do site | |
| Service, Article, Product, ou outro | | |
| BreadcrumbList | sim | |
| Person (autor) | se houver autor | |

Veja [dados-estruturados.md](../references/dados-estruturados.md). Gerar e validar: `scripts/schema.py`.

## 10. Critérios de pronto

- [ ] Termo, intenção e página dona confirmados.
- [ ] Título e descrição únicos, nos limites.
- [ ] Um H1; H2 em ordem; resposta direta no topo.
- [ ] Matéria-prima própria do cliente usada.
- [ ] Nenhum parágrafo repetido de outra página do site.
- [ ] Números com fonte e data.
- [ ] Autor, data e fontes visíveis.
- [ ] Imagens reais com alt e dimensões.
- [ ] Links internos de e para a página dona, com âncora descritiva.
- [ ] Schema válido e igual ao texto visível.
- [ ] CTA e evento de conversão funcionando.
- [ ] `scripts/rastreio.py` sem aviso para a URL.
- [ ] Sitemap atualizado; indexação pedida se for página que vende.
- [ ] Sem travessão longo, sem placeholder.

## 11. Aprovação

| Quem | Papel | Data | Aprovado? |
|---|---|---|---|
| | Dono do negócio | | |
| | Profissional validador (YMYL) | | |
| | Quem publica | | |

Medição: registre cliques, impressões e posição aos 28 e 90 dias da publicação.
