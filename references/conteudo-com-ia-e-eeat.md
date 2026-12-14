# Conteúdo com IA e E-E-A-T

Use ao produzir texto com apoio de IA, ao revisar o que já foi publicado em escala e ao decidir atualizar, juntar ou cortar páginas. Regras de página: [on-page.md](on-page.md). Plano por camadas: [conteudo.md](conteudo.md).

## O que o Google pune e o que não pune

O Google não pune texto por ter sido escrito com IA. Pune **conteúdo em escala feito para ranquear sem valor para quem lê** ("scaled content abuse", política de março de 2024). O sistema de conteúdo útil faz parte do núcleo do ranqueamento. Duas perguntas decidem: este texto traz algo que o leitor não achava em outro lugar? Uma pessoa com conhecimento real responderia assim?

Políticas relacionadas de março de 2024: "site reputation abuse" (hospedar conteúdo de terceiros para herdar a força do site) e "expired domain abuse" (comprar domínio vencido para herdar autoridade).

## Regras para usar IA sem cair no abuso

| Regra | Por que | Como verificar |
|---|---|---|
| **Fonte própria primeiro**: falas, casos, dados, fotos e processo do cliente entram no pedido à IA | Sem fonte própria, o texto repete o que todos já dizem | Cada página tem pelo menos 1 elemento que só o cliente tem (caso, número, foto, preço, processo) |
| **Revisão humana antes de publicar** | A IA erra fato, número e norma | Nome do revisor registrado; checklist abaixo preenchido |
| **Fato com lastro** | Número e lei inventados derrubam a confiança (lei 8) | Cada número tem fonte e data; dado externo é marcado |
| **Nada de texto modular repetido entre páginas** | Páginas que trocam só a cidade ou o nome são o padrão clássico de escala | Busque parágrafos idênticos antes de publicar (veja abaixo) |
| **Voz e exemplos reais** | Autenticidade se vê na linguagem | Leia em voz alta; soa como o profissional falando? |
| **Um objetivo por página** | Página que cobre tudo não responde nada | A página tem uma pergunta e uma resposta no topo |
| **Pare quando a fonte acabar** | Encher de texto para atingir contagem de palavras é enrolação | Tamanho segue a pergunta, não uma meta fixa |

### Procurar parágrafos idênticos antes de publicar

- [ ] Pegue 3 frases longas do texto novo e busque por elas entre aspas no próprio site (`site:exemplo.com.br "frase"`).
- [ ] `scripts/rastreio.py` aponta títulos, descrições e H1 duplicados; trate parágrafos repetidos como o mesmo problema.
- [ ] Mais de 30% do texto igual a outra página do site: reescreva com dado específico ou junte as páginas.
- [ ] Páginas de cidade iguais, exceto o nome da cidade: pare e releia a lei 3.

## Fluxo recomendado

1. Defina o termo, a intenção e a página dona ([pesquisa-de-palavras.md](pesquisa-de-palavras.md)).
2. Reúna a matéria-prima: falas do especialista, casos, fotos, preços, perguntas do WhatsApp.
3. Preencha o brief ([templates/brief-de-pagina.md](../templates/brief-de-pagina.md)).
4. Peça rascunho à IA **com a matéria-prima colada**, não só o tema.
5. Revise: fato, tom, resposta direta, lacunas. Corte o que for genérico.
6. Valide com o profissional se for YMYL.
7. Publique com autor, data e fontes. Peça indexação só das páginas importantes.
8. Meça no Search Console e atualize após 28 e 90 dias.

## E-E-A-T e YMYL

- **Experiência**: mostre que quem escreve fez ou viu: foto própria, passo a passo, erro e solução.
- **Especialidade**: quem assina tem formação ou prática comprovável, com registro quando existir.
- **Autoridade**: terceiros citam a marca ou o autor.
- **Confiança**: contato real, política clara, fonte para cada afirmação.
- **YMYL** (saúde, finanças, direito, segurança): só publique com **validação do profissional responsável**, com nome e registro na página. Por que: erro nessa área causa dano ao leitor. Como verificar: o texto tem revisor identificado e data de revisão.
- Não diagnostique, não prometa cura nem retorno financeiro. Linguagem de orientação, com chamada para consulta.
- Dado de saúde ou lei: cite a fonte primária (órgão, norma, estudo), com data.

## Páginas de cidade

Só publique com **busca medida para o termo com a cidade e atendimento real** ali (lei 3; ver [conteudo.md](conteudo.md)). Cada página precisa de conteúdo que só existe naquela cidade: casos, fotos, equipe, endereço, prazo local, bairros atendidos.

- [ ] Existe volume ou impressão para "serviço + cidade"?
- [ ] A empresa atende de fato lá (equipe, endereço ou rota)?
- [ ] A página tem pelo menos 3 elementos exclusivos da cidade?
- [ ] Não: não crie. Use uma única página de "áreas atendidas" com lista curta e real.

## Atualização de conteúdo

O decaimento é normal: páginas perdem cliques com o tempo. Use `scripts/oportunidades.py` para listar as que caíram e as que estão em alta.

Ordem do que reescrever:

1. **Páginas na zona de ataque** (posições 8 a 20) com impressão: ganho mais rápido.
2. **Páginas que vendem** e perderam cliques nos últimos 90 dias.
3. **Posição boa e CTR baixo**: revise título e descrição, depois de olhar a SERP (lei 7).
4. **Guias com informação vencida** (preço, lei, versão, ano).
5. Por último, o resto.

- [ ] Atualize de verdade: dado novo, exemplo novo, resposta mais clara. Mudar só a data é enganar leitor e robô.
- [ ] Registre antes e depois: cliques, impressões e posição dos 28 dias antes e depois.
- [ ] Mantenha a URL. Mudou o tema, crie nova página.

## Poda e consolidação

**Meça antes de cortar** (lei 4). Num dos casos, as páginas de cidade eram a maior fonte de impressões do site, e nenhum corte sem medir teria acertado.

| Situação | Ação | Por que |
|---|---|---|
| Duas páginas competem pelo mesmo termo, ambas com algum valor | **Juntar** na melhor e 301 da outra | Concentra sinais e remove a canibalização |
| Página com tráfego ou link, tema ainda relevante | Atualizar, não cortar | Já tem sinal |
| Página sem tráfego em 12 meses, sem link, com equivalente | **301** para a equivalente | Preserva o pouco que há |
| Página sem tráfego, sem link, sem equivalente útil | **410** | Diz ao Google que saiu de vez |
| Página fina, útil só para o usuário (obrigado, filtro) | `noindex`, mantém no ar | Sai do índice sem quebrar |
| Conteúdo fora do negócio, que atrai visita que não vira lead | Avalie: cai quando o Google reavalia | Cuidado com lote grande |

- [ ] Liste as páginas candidatas com cliques, impressões e links (Search Console e rastreio).
- [ ] Corte em lotes pequenos e meça 28 dias entre lotes.
- [ ] Nunca 301 em massa para a home. Redirecione para equivalente ou use 410.
- [ ] Atualize o sitemap e os links internos que apontavam para a removida.
- [ ] Guarde a lista do que foi cortado e quando, em `seo/medicoes/<data>/`.

## Cadência realista

| Tamanho da equipe | Ritmo | Meta honesta |
|---|---|---|
| Um profissional, pouco tempo | 2 a 4 páginas por mês, bem feitas | Qualidade e atualização, não volume |
| Equipe pequena | 1 a 2 páginas por semana | Guia novo + reescrita por semana |
| Cliente envia material | O ritmo é o do material | Sem fala do cliente, não há conteúdo próprio |

- Reescrita de páginas com impressão rende antes de página nova.
- Resultado orgânico em busca disputada leva de 3 a 6 meses; diga com essas palavras.
- Nunca prometa quantidade de artigos como resultado. Entrega é prazo, não posição.

## Checklist de revisão antes de publicar

- [ ] Há matéria-prima própria do cliente na página.
- [ ] Nenhum parágrafo repetido de outra página do site.
- [ ] Cada número e norma tem fonte e data.
- [ ] Autor, revisor (se YMYL) e data visíveis.
- [ ] Resposta direta de 40 a 60 palavras no topo.
- [ ] Sem superlativo sem prova, sem travessão longo, sem placeholder.
- [ ] Links internos de e para a página dona.
- [ ] Marcado no brief quem aprovou.
