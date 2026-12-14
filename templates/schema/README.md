# Modelos de dados estruturados (JSON-LD)

Use para montar o grafo de uma página. Regras e tabela de tipos em [../../references/dados-estruturados.md](../../references/dados-estruturados.md).

## Como funcionam

- Cada arquivo é JSON válido com `@context` e `@graph`. Os `@id` são **fixos** e se referenciam entre arquivos.
- Placeholders `{{...}}` são texto a trocar. Antes de publicar, nenhum `{{` pode sobrar: `grep -l "{{" arquivo.jsonld` deve voltar vazio. `scripts/schema.py` também acusa.
- `{{dominio}}` vira o host oficial (por exemplo `exemplo.com.br`), igual ao canonical.

## `@id` usados

| `@id` | Entidade | Arquivo que a define |
|---|---|---|
| `https://{{dominio}}/#empresa` | Organization, LocalBusiness ou MedicalBusiness | `organizacao`, `negocio-local` ou `saude` (escolha **um**) |
| `https://{{dominio}}/#fundador` | Person ou Physician | `pessoa` ou `saude` |
| `https://{{dominio}}/#site` | WebSite | `site-e-pagina` |
| `<URL da página>#pagina` | WebPage | `site-e-pagina`, `servico`, `saude` |
| `<URL do serviço>#servico` | Service | `servico` |

Os arquivos de página (`artigo`, `faq`, `breadcrumb`, `servico`, `produto`) apontam para `#empresa` e `#site`. Se a empresa não estiver na mesma página, o `@id` ainda vale: é uma referência.

## Montar o grafo

1. **Home:** `organizacao` (ou `negocio-local`, ou `saude`) + `pessoa` + `site-e-pagina`, num só `@graph`.
2. **Página de serviço:** `servico` + `breadcrumb` + `faq` (se há perguntas visíveis). A entidade completa não precisa repetir; basta a referência `{"@id": "https://{{dominio}}/#empresa"}` já presente nos nós.
3. **Post:** `artigo` + `breadcrumb`.
4. **Produto:** `produto` + `breadcrumb`.
5. Junte os nós de cada arquivo numa lista só:

```json
{
  "@context": "https://schema.org",
  "@graph": [ { "...nó de organizacao..." }, { "...nó de pessoa..." }, { "...nó de site-e-pagina..." } ]
}
```

Copie os objetos de dentro de cada `@graph` para o `@graph` único. Um bloco por página.

## Onde colocar

```html
<script type="application/ld+json">
{ ...o grafo... }
</script>
```

- No `<head>` ou no fim do `<body>`, **no HTML inicial** (SSR, SSG ou prerender), não injetado por JavaScript. Robôs de IA sem JS não leem.
- Um único bloco por página; se o tema ou o plugin já gera um, desligue o duplicado.
- SPA: o script de prerender ou de servidor injeta o bloco por rota ([../../references/plataformas.md](../../references/plataformas.md)).

## Regras de uso

- Só o que está visível na página. FAQ, preço e horário no JSON-LD precisam existir no texto.
- Sem avaliação da própria empresa (`AggregateRating`) em Organization ou LocalBusiness: o Google não mostra estrelas e pode agir. Por isso nenhum modelo traz nota.
- `negocio-local` só com endereço real. Sem endereço, use `organizacao` com `areaServed`.
- Saúde: use `saude`, só depois de o profissional validar o texto, e com registro profissional visível.
- `produto`: `shippingDetails`, `hasMerchantReturnPolicy` e os prazos de exemplo (`handlingTime`, `transitTime`, `merchantReturnDays`) são **valores de exemplo**; troque pelos reais da loja. Sem política de frete ou devolução real, remova o bloco.
- `faq`: resultado rico restrito a sites governamentais e de saúde desde ago/2023; nos outros, serve como marcação semântica e para IAs.
- Não use `HowTo` (descontinuado) nem `SearchAction` para caixa de busca de sitelinks (descontinuada em nov/2024).

## Validar

1. JSON: `python3 -c "import json,glob;[json.load(open(f)) for f in glob.glob('*.jsonld')]"` (os modelos com `{{ }}` passam; o `{{` está dentro de textos).
2. `python3 scripts/schema.py https://exemplo.com.br/pagina/` na página publicada.
3. Teste de Rich Results do Google e validator.schema.org.
4. Search Console > Melhorias, depois de alguns dias.
