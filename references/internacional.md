# SEO internacional: hreflang e estrutura

Use quando o site atende mais de um idioma ou país, ou quando as impressões vêm de um mercado que o site não atende. Para um site de um só idioma e país, não adicione hreflang.

## Idioma x país

- Idioma é o que a pessoa lê (`pt`, `en`, `es`). País é onde ela está ou o mercado que você atende (`BR`, `PT`, `US`).
- Só vale separar por país quando muda algo real: moeda, preço, frete, lei, telefone, endereço. Só traduzir sem mudar nada não precisa de uma versão por país.
- Pergunte primeiro: em quais mercados há cliente e atendimento? Página por mercado sem atendimento é o erro das páginas de cidade ([casos.md](casos.md)).

## Estrutura de URL

| Opção | Exemplo | Vantagem | Custo |
|---|---|---|---|
| ccTLD | `exemplo.com.br`, `exemplo.pt` | Sinal forte de país; confiança local | Autoridade dividida; um domínio por mercado para manter |
| Subpasta | `exemplo.com/pt-br/`, `/en/` | Autoridade concentrada; um domínio; simples de medir | Sinal de país vem do hreflang e do conteúdo |
| Subdomínio | `pt.exemplo.com` | Dá para hospedar separado | Tratado como site à parte; autoridade dividida |

Regra de partida: subpasta, a menos que haja motivo jurídico ou de marca para ccTLD. Escolha uma e não misture. O Google ignora o código de país na meta; não use `meta language` como sinal.

## hreflang

Diz ao Google qual versão mostrar a quem. Dica, não ordem.

- [ ] **Retorno obrigatório:** se A aponta para B, B aponta para A. Sem retorno, o Google ignora o par. É o erro mais comum.
- [ ] **Autorreferência:** cada página lista a si mesma no conjunto.
- [ ] **`x-default`:** a versão para quem não encaixa (seletor de idioma ou o idioma principal).
- [ ] **Códigos ISO:** idioma em ISO 639-1 (`pt`, `en`), país opcional em ISO 3166-1 alfa-2 (`BR`). Formato `pt-BR`, nunca `pt-br-` nem `br` sozinho. País sem idioma não existe. `en-UK` está errado; o certo é `en-GB`.
- [ ] **URL absoluta**, com o mesmo host e a mesma barra final do canonical. Canonical autorreferente em cada versão; nunca canonical de `/en/` para `/pt/`.
- [ ] **Equivalente de verdade:** cada URL do conjunto aponta para a página equivalente, não para a home do outro idioma.
- [ ] **Um método só:** head, cabeçalho HTTP ou sitemap.

| Onde | Quando | Atenção |
|---|---|---|
| `<link rel="alternate" hreflang>` no head | Poucas versões | Dobra o head a cada idioma; mantenha gerado pelo código |
| Sitemap (`xhtml:link`) | Muitas páginas e idiomas | Não pesa o HTML; todas as versões em cada `<url>` |
| Cabeçalho HTTP `Link` | PDFs e não-HTML | Raro |

Exemplo no head:

```html
<link rel="alternate" hreflang="pt-BR" href="https://exemplo.com/pt-br/servico/">
<link rel="alternate" hreflang="en" href="https://exemplo.com/en/service/">
<link rel="alternate" hreflang="x-default" href="https://exemplo.com/en/service/">
```

Teste: `scripts/rastreio.py` confere retorno, autorreferência e códigos. Search Console: relatório de segmentação internacional foi descontinuado; use o desempenho filtrado por país e idioma do navegador.

## Conteúdo traduzido de verdade

- [ ] Tradução feita por pessoa ou revisada por falante nativo, com os termos que o mercado busca (a palavra de busca em Lisboa não é a de São Paulo).
- [ ] Título, descrição, H1, alts e URL traduzidos. Slug em outro idioma ajuda.
- [ ] Tradução automática crua em massa é conteúdo de baixa qualidade; não publique sem revisão.
- [ ] Dados locais por versão: moeda, telefone com DDI, endereço, horário, prova social do mercado.
- [ ] Seletor de idioma com links `<a href>` reais, sem redirecionar sozinho.

## Redirect por IP ou idioma: nunca

- [ ] **Não redirecione por IP nem por `Accept-Language`.** O Googlebot rastreia sobretudo de IPs dos EUA e sem preferência de idioma; ele vê só uma versão e nunca as outras. Por quê: as outras versões somem do índice.
- [ ] Sugira com um banner ("Ver em português?") e deixe a pessoa escolher. Lembre a escolha em cookie.
- [ ] Não bloqueie país no firewall para páginas que devem indexar.
- Teste: `curl -sIL -H "Accept-Language: en" <url>` e `curl -sIL -H "Accept-Language: pt-BR" <url>` devem dar a mesma resposta para a mesma URL.

## Caso: home no idioma errado para o mercado

Um site para um mercado estrangeiro tinha a home no idioma de um terceiro mercado, com CTR de 0,1% na posição 28 (ver [casos.md](casos.md)). Hipótese, ainda a confirmar: as impressões vinham de buscas de outro mercado, onde a home não correspondia à intenção.

Como investigar:
- [ ] Search Console > Desempenho > filtro por País e por Consulta. Quais países e quais termos geram a impressão?
- [ ] O idioma e a moeda da home batem com o país dominante?
- [ ] Se a demanda é de um mercado que você atende: página no idioma dele, `hreflang` e título na língua da busca.
- [ ] Se a demanda é de um mercado que você não atende: não corra atrás do volume; ajuste a página ao mercado real e aceite o CTR baixo do resto.
- [ ] Compare o CTR por país antes de mexer no título: média misturada engana.

## Checklist

- [ ] Mercados com atendimento listados e decididos.
- [ ] Estrutura única (subpasta, ccTLD ou subdomínio) escolhida.
- [ ] hreflang com retorno, autorreferência e `x-default`.
- [ ] Canonical autorreferente por versão e host fixo.
- [ ] Sem redirect por IP ou idioma.
- [ ] Sitemap com todas as versões, enviado por propriedade.
- [ ] Dados estruturados com `inLanguage` e `areaServed` coerentes ([dados-estruturados.md](dados-estruturados.md)).
