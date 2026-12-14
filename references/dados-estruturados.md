# Dados estruturados (schema.org, JSON-LD)

Use ao montar ou auditar o JSON-LD de um site. Modelos prontos em `templates/schema/`; validação com `scripts/schema.py`.

## Para que serve

| Uso | O que muda | Expectativa honesta |
|---|---|---|
| Entendimento da entidade | Google e IAs ligam marca, fundador, endereço e perfis sociais ao mesmo "quem" | Efeito mais seguro; não é fator de ranking direto |
| Resultado rico | Estrelas, preço, trilha de navegação, painel | Só alguns tipos ainda geram (tabela abaixo); Google decide caso a caso |
| IA/GEO | Fato explícito e legível por máquina sobre a entidade | Sem prova de que cite mais; ajuda a consistência (ver [geo.md](geo.md)) |

Schema não substitui conteúdo visível. Marcação sem texto correspondente não rende nada e pode gerar ação manual.

## O grafo com `@id`

Em vez de blocos soltos, declare entidades com `@id` fixo e ligue por referência. Um único `<script type="application/ld+json">` com `@graph` por página.

```
Organization / LocalBusiness  (@id: https://exemplo.com.br/#empresa)
  founder -> Person           (@id: https://exemplo.com.br/#fundador)
WebSite                       (@id: https://exemplo.com.br/#site, publisher -> #empresa)
WebPage                       (@id: https://exemplo.com.br/pagina/#pagina, isPartOf -> #site, about -> #empresa)
Service                       (@id: https://exemplo.com.br/servico/#servico, provider -> #empresa)
```

- [ ] `@id` é um identificador, não precisa abrir. Use a URL da página mais `#fragmento` e **nunca mude** depois.
- [ ] A entidade completa (com `address`, `sameAs`) fica numa página só, em geral a home. Nas outras páginas, só a referência `{"@id": "..."}`; ou repita completa se o site é pequeno e a repetição é idêntica.
- [ ] Host do `@id` fixo, o oficial. Em site multi-tenant, monte com o domínio do tenant, nunca com o host da requisição sem validar.
- [ ] Mesmo nome, telefone e endereço do Perfil do Google e do rodapé (NAP).

## Tipo, uso e resultado rico

Situação em dezembro de 2026. Confira a galeria de recursos de pesquisa do Google antes de prometer qualquer resultado visual.

| Tipo | Quando usar | Resultado rico hoje | Obrigatórios (mínimo útil) |
|---|---|---|---|
| Organization | Home de empresa sem endereço atendido ao público | Informação de marca e logo; sem resultado rico garantido | `name`, `url`; recomendados `logo`, `sameAs`, `founder` |
| LocalBusiness (e subtipos) | Negócio com endereço real e horário | Painel e mapa vêm do Perfil do Google, não do schema | `name`, `address`; recomendados `telephone`, `geo`, `openingHoursSpecification`, `hasMap`, `areaServed` |
| Person | Fundador, profissional, autor | Nenhum; reforça a entidade | `name`; recomendados `jobTitle`, `sameAs`, `worksFor` |
| WebSite | Home | Nome do site nos resultados. A caixa de busca de sitelinks foi descontinuada em nov/2024; não marque `SearchAction` para isso | `name`, `url` |
| WebPage | Toda página | Nenhum; conecta a página ao grafo | `@id`, `url`, `name`, `isPartOf` |
| Service | Página de serviço | Nenhum | `name`, `provider`; recomendados `areaServed`, `serviceType` |
| BreadcrumbList | Páginas internas com trilha visível | Trilha no resultado | `itemListElement` com `position`, `name`, `item` |
| FAQPage | Perguntas e respostas visíveis na página | Resultado rico restrito a sites governamentais e de saúde desde ago/2023; para os demais, só marcação semântica | `mainEntity` com `Question` e `acceptedAnswer` |
| Article / BlogPosting | Post e guia | Sem rico dedicado; elegível a Notícias e Descobrir | `headline`, `datePublished`, `author`; recomendados `dateModified`, `image` |
| Product + Offer | Página de produto com preço e compra | Snippet de produto e listagem de comerciante | `name`, `image`, `offers` (`price`, `priceCurrency`, `availability`); recomendados `shippingDetails`, `hasMerchantReturnPolicy` |
| AggregateRating / Review | Avaliação real, de terceiros, exibida na página | Estrelas só em tipos elegíveis (produto, por exemplo) | `ratingValue`, `reviewCount` ou `ratingCount` |
| MedicalBusiness / Physician / MedicalWebPage | Clínica, médico, página de saúde | Nenhum rico garantido; reforça a entidade em YMYL | `name`, `address`; Physician com `medicalSpecialty` |
| Event, JobPosting, Recipe, VideoObject | Quando o conteúdo é esse | Rico elegível | Ver a documentação de cada um |
| HowTo | Não use | Descontinuado | Nenhum |

## Regras

- [ ] **Só o que está visível na página.** Preço, FAQ, avaliação e horário no JSON-LD precisam existir no texto. Por quê: marcação invisível é violação de diretriz.
- [ ] **Sem avaliação self-serving.** Não marque `AggregateRating` da própria empresa em `Organization` ou `LocalBusiness` com nota que você mesmo escreveu. O Google não exibe estrelas para isso.
- [ ] **Sem LocalBusiness sem endereço real.** Negócio só online ou que atende na casa do cliente usa `Organization` com `areaServed`. Endereço inventado ou de coworking sem operação é problema de Perfil do Google.
- [ ] **Saúde:** use `MedicalBusiness` ou `Physician` (e `MedicalWebPage` na página), com registro profissional visível. Conteúdo YMYL só sobe validado pelo profissional.
- [ ] **FAQ gerado do texto visível**, resposta completa também no HTML. Não repita a mesma FAQ em todas as páginas.
- [ ] **Datas em ISO 8601** (`2026-12-14` ou com fuso). `dateModified` só muda quando o conteúdo muda.
- [ ] **Sem placeholder.** `{{...}}` esquecido no ar invalida o bloco; o `scripts/schema.py` acusa.
- [ ] **JSON-LD no HTML inicial**, não injetado por JavaScript tardio: robôs de IA sem JS não leem (ver [indexacao.md](indexacao.md)).
- [ ] Um tipo por entidade; subtipo mais específico quando existir (`Dentist`, `LegalService`), não `LocalBusiness` genérico se há um melhor.

## Como validar

1. `python3 scripts/schema.py https://exemplo.com.br/` lista os blocos, confere JSON válido, `@id` referenciados que não existem, campos obrigatórios e placeholders.
2. Teste de Rich Results (Rich Results Test) do Google, com a URL ao vivo: diz se o tipo é elegível a resultado rico.
3. validator.schema.org: confere a sintaxe contra o vocabulário, sem opinar sobre elegibilidade.
4. Search Console > Melhorias: erros e avisos por tipo, em dias ou semanas.
5. `curl -s <url> | grep -c 'application/ld+json'` confirma que está no HTML sem JavaScript.

Erro no teste do Google pesa mais que aviso. Aviso de campo recomendado pode ficar, se você não tem o dado.

## Erros comuns

| Erro | Efeito | Correção |
|---|---|---|
| Dois blocos duplicados (tema + plugin) com `@id` diferente | Entidade duplicada | Desligue um; deixe o plugin ou o manual |
| `@id` mudando a cada página ou com host da requisição | Grafo quebrado | Fixe host e fragmento |
| `url` com `http://` ou `www` fora do oficial | Sinal contraditório | Use o host canônico |
| `logo` com imagem pequena, SVG ou URL quebrada | Logo ignorado | PNG ou JPG, quadrado ou largo, acessível sem login |
| `sameAs` com perfil que não existe ou não é seu | Entidade errada | Só perfis oficiais ativos |
| Telefone sem DDI (`+55`) | Dado ambíguo | Formato `+55 11 99999-9999` |
| `openingHours` que não bate com o Perfil do Google | Inconsistência de NAP | Fonte única, copie do Perfil |
| Avaliação copiada de terceiro sem autorização ou sem exibir na página | Ação manual | Remova |
| JSON com vírgula sobrando ou aspas curvas | Bloco inteiro ignorado | Valide antes de publicar |
| Schema de Product em página de serviço | Aviso e perda de confiança | Use `Service` |
