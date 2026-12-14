# Pesquisa de palavras: o mapa de buscas

Use antes de planejar conteúdo, de criar página nova ou de reorganizar o site. O produto final é uma planilha com uma página dona por termo.

## Princípios

- **Fundo de funil primeiro.** Quem busca "serviço + cidade" ou "preço de serviço" está perto de comprar. Por que: pouca busca com alta intenção rende mais contato que muita busca de curiosidade (ver [casos.md](casos.md)). Como verificar: os 5 primeiros termos do mapa têm intenção comercial ou transacional.
- **Volume é estimativa.** Nenhuma ferramenta mede busca real; o Keyword Planner agrupa faixas e as pagas modelam. Por que: decidir só por volume leva a termo grande e sem venda. Como verificar: cruze com impressões reais do Search Console.
- **Termo sem busca não vira página.** Ver lei 3 do método e [conteudo.md](conteudo.md).
- **Uma página dona por termo.** Duas páginas no mesmo termo se canibalizam.
- **Fale como quem busca.** O setor diz "termo técnico"; o cliente diz o termo popular. Use o do cliente no título e o técnico no corpo.

## Fontes sem ferramenta paga

| Fonte | O que dá | Como usar |
|---|---|---|
| Search Console do próprio site | Consultas reais, impressões, posição | `scripts/oportunidades.py`: zona de ataque (8 a 20), consultas em alta, lacuna de CTR. Comece por aqui |
| Autocomplete do Google | Variações que as pessoas digitam | Digite o termo, depois o termo + cada letra. Anote em janela anônima, com a cidade certa |
| "As pessoas também perguntam" | Perguntas ligadas ao termo | Expanda 2 níveis. Cada pergunta é candidata a H2 |
| Buscas relacionadas (rodapé da SERP) | Termos vizinhos | Liste os que mudam a intenção (ex.: "preço", "perto de mim") |
| Perguntas do comercial e do WhatsApp | A linguagem exata do lead | Peça 30 conversas recentes e marque dúvidas repetidas |
| Falas reais do cliente (áudio, vídeo, atendimento) | Objeções, termos, exemplos | Transcreva e agrupe por tema. Um site de saúde virou 18 artigos a partir de 110 falas |
| Google Trends | Sazonalidade e comparação entre dois termos | Compare termos entre si. Não use como volume absoluto |
| Keyword Planner (conta de anúncios) | Faixas de volume e ideias | Use para ordenar termos, não para prometer tráfego. Sem gasto ativo, as faixas ficam largas |
| Concorrentes | Quais páginas ranqueiam | Busque o termo e abra os 5 primeiros. Anote o tipo de página |
| Perfil do Google (Desempenho) | Buscas que mostram o perfil | Útil em busca local. Exportar mês a mês |

- [ ] Abra o Search Console antes de qualquer outra fonte. Sem dados, diga "sem dados do Search Console ainda".
- [ ] Registre a fonte de cada termo na planilha.
- [ ] Busque sempre em janela anônima e anote cidade e aparelho. Por que: a SERP muda por local e dispositivo.

## Com ferramenta paga: o que olhar

- Dificuldade e volume são **modelos**: use como ordenação, não como verdade.
- Veja quais termos os concorrentes diretos ranqueiam e você não (lacuna de conteúdo).
- Veja a página que mais traz tráfego ao concorrente: dá o tipo de conteúdo que o Google recompensa no nicho.
- Filtre por intenção (comercial, transacional) e por país e idioma certos.
- Desconfie de volume alto em termo ambíguo. Confirme na SERP.
- Não pague ferramenta para o que o Search Console já responde.

## Intenção

| Intenção | Sinal no termo | Página que serve |
|---|---|---|
| Informacional | "o que é", "como", "por que" | Guia ou artigo com resposta direta |
| Comercial | "melhor", "comparativo", "vale a pena", "opinião" | Comparativo, guia de escolha |
| Transacional | "preço", "contratar", "comprar", "orçamento" | Página de serviço, categoria ou produto |
| Navegacional | nome da marca ou do produto | Home ou página da marca |
| Local | serviço + cidade, "perto de mim" | Página de serviço local e Perfil do Google |

### Como ler a SERP para descobrir a intenção

O Google mostra o que as pessoas mais clicam. Busque o termo e olhe o **tipo de resultado dominante**.

| Dominam a SERP | Intenção real | O que fazer |
|---|---|---|
| Páginas de serviço de empresas | Transacional | Página de serviço dona do termo |
| Artigos e guias | Informacional | Guia. Página de venda não entra |
| Mapa com 3 perfis | Local | Perfil do Google primeiro, página depois |
| Listagens de marketplace ou categorias | Compra de produto | Categoria (ver [ecommerce.md](ecommerce.md)) |
| Notícias, vídeos, fóruns | Curiosidade ou golpe | Descarte ou mude o ângulo |
| Resumo de IA no topo | Resposta rápida | Escreva resposta direta citável (ver [on-page.md](on-page.md)) |

- [ ] Para cada termo do top 10 de prioridade, abra os 5 primeiros resultados e anote tipo, tamanho e o que eles têm que você não tem.
- [ ] Se o tipo dominante não é o da sua página, mude a página ou o termo. Por que: página de venda raramente ganha de guia em busca informacional.

## Armadilha: termo tomado por outro assunto

Antes de investir, leia a SERP inteira. "Recuperação de dinheiro" é dominada por golpe de Pix. O nome de uma marca pode coincidir com um produto de outro setor. Como verificar: nos 10 primeiros resultados, quantos são do seu assunto? Menos de 3: descarte ou use termo mais específico.

## Clusters e página dona

1. Agrupe termos que a mesma página responde (singular e plural, sinônimos, variações de pergunta).
2. Se o Google mostra os mesmos resultados para dois termos, são um só cluster: uma página.
3. Escolha a **página dona** do cluster: a que vende (serviço, categoria) ou o guia que responde.
4. Termos de apoio viram H2, perguntas e links internos para a página dona.
5. Dois clusters distintos exigem duas páginas. Não misture.

- [ ] Nenhum termo principal aparece em duas linhas da planilha com páginas diferentes.
- [ ] Rode `scripts/oportunidades.py` e confira a canibalização das consultas.

## Planilha do mapa de buscas

| Termo | Intenção | Volume (fonte) | Dificuldade percebida | Página dona | Prioridade |
|---|---|---|---|---|---|
| serviço + cidade | transacional/local | faixa do Keyword Planner (data) ou impressões do Search Console | baixa/média/alta, pelos 5 primeiros da SERP | /servico-cidade/ | alta |

- **Volume (fonte):** sempre com a fonte e a data. Sem fonte, escreva "n/d".
- **Dificuldade percebida:** o que você viu na SERP (quantos sites de marca grande, quantas páginas fracas), não um índice.
- **Página dona:** URL existente ou "criar".

## Como priorizar

Pontue de 1 a 3 e multiplique valor e chance, depois divida pelo esforço.

| Critério | 1 | 2 | 3 |
|---|---|---|---|
| Valor do negócio | curiosidade | apoia a venda | fundo de funil, serviço que gera receita |
| Chance real | SERP dominada por marcas gigantes | disputável em meses | já está nas posições 8 a 20 ou SERP fraca |
| Esforço | página nova com pesquisa e prova | reescrever página | ajustar título e resposta |

Prioridade = valor × chance ÷ esforço. Ordem de ataque: o que já tem impressão (reescrever), páginas que vendem, guias de perguntas reais, escala por último.

## Checklist do mapa

- [ ] Search Console lido primeiro.
- [ ] Pelo menos 3 fontes sem ferramenta paga usadas.
- [ ] Intenção confirmada na SERP de cada termo prioritário.
- [ ] Termos tomados por outro assunto descartados.
- [ ] Uma página dona por cluster.
- [ ] Planilha com fonte e data de cada volume.
- [ ] Prioridade calculada e revisada com o dono do negócio.
- [ ] Refaça o mapa a cada 90 dias com os dados novos do Search Console.
