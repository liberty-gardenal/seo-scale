# On-page: a página que o Google e as IAs entendem

Use ao escrever, revisar ou auditar uma página. Para a estrutura do site, veja [arquitetura-e-links.md](arquitetura-e-links.md). Para o termo e a intenção, veja [pesquisa-de-palavras.md](pesquisa-de-palavras.md).

## Título (title)

- Uma frase que responde o que a busca pede. Por que: é o que o usuário lê antes de clicar.
- **Limite em pixels, não em caracteres.** O Google corta por largura, cerca de 600 px no desktop. Na prática, 55 a 65 caracteres. "W" e "M" ocupam mais que "i" e "l". Como verificar: `scripts/rastreio.py` lista títulos acima de 65 caracteres; confirme os limítrofes no resultado real.
- Termo principal no começo. Marca no fim, separada por `|`.
- Título único por página. Duplicado confunde a escolha da página dona.
- **O Google reescreve títulos com frequência** quando o título é vago, repetido, longo, cheio de palavras-chave ou diferente do H1. Reescreva só depois de olhar a SERP real (lei 7). Como verificar: busque o termo e compare o que aparece com o seu `<title>`.

| Tipo de página | Fórmula | Exemplo |
|---|---|---|
| Serviço local | `serviço + cidade: diferencial concreto \| Marca` | Troca de piso em Curitiba: prazo e garantia \| Exemplo |
| Serviço nacional ou B2B | `serviço para segmento: resultado \| Marca` | Software de frota para transportadoras \| Exemplo |
| Guia ou artigo | `pergunta ou tema: o que o leitor leva` | Quanto custa instalar painel solar: faixas e o que muda |
| Categoria (e-commerce) | `categoria + atributo + quantos` | Tênis de corrida masculino: 48 modelos |
| Produto | `produto + modelo + atributo` | Tênis Modelo X preto, tamanho 42 |
| Comparativo | `A ou B: quando cada um vale` | Plano anual ou mensal: quando cada um vale |
| Home | `Marca: o que faz, para quem, onde` | Exemplo: contabilidade para clínicas em Florianópolis |
| Sobre / contato | `Sobre a Marca: quem somos e onde atendemos` | Contato \| Exemplo, Florianópolis |

- [ ] Sem título com lista de palavras separadas por vírgula.
- [ ] Sem "Início", "Home" ou "Página inicial" no título.

## Meta description

- 70 a 165 caracteres. Por que: acima disso o Google corta; ela não é fator direto de ranking, mas muda o clique.
- Conteúdo: o que a página entrega, uma prova com número verdadeiro, a ação ("peça orçamento").
- O Google reescreve a descrição conforme a busca. Escreva a melhor para o termo principal.
- Única por página. Como verificar: `scripts/rastreio.py` aponta ausentes e duplicadas.
- [ ] Sem promessa de posição, prazo de Google ou superlativo sem prova (ver [promessas.md](promessas.md)).

## H1, H2 e H3

- [ ] **Um** H1 por página, com o tema do título (não precisa ser idêntico). Por que: diz ao leitor e ao robô do que se trata. Como verificar: `scripts/rastreio.py`.
- [ ] H2 são as seções que respondem às perguntas do leitor; H3 só dentro de um H2.
- [ ] Sem pular nível (H1 direto para H3).
- [ ] Não use H2 só para estilizar texto, nem coloque o logotipo ou o menu em H1.
- [ ] Prefira H2 em forma de pergunta quando a busca é uma pergunta.

## Primeiro parágrafo: resposta direta

- **40 a 60 palavras** que respondem a pergunta do título, logo abaixo do H1 ou do H2. Por que: o Google e as IAs extraem esse bloco como resposta.
- Comece pela resposta, não pela história da empresa.
- Inclua o termo e, se for local, a cidade. Sem enrolação ("neste artigo vamos ver").
- Como verificar: copie o parágrafo; ele faz sentido sozinho, fora da página?

## Slug (URL)

- [ ] Curto, minúsculo, com hífen, só o termo principal: `/troca-de-piso-curitiba/`.
- [ ] Sem acento, sem parâmetro, sem data, sem palavras vazias ("de-a-para").
- [ ] Não troque slug de página que já ranqueia. Se trocar, 301 da antiga para a nova (ver [tecnico.md](tecnico.md)).
- [ ] Canonical igual ao endereço final.

## Imagens

- [ ] **Alt descritivo** do que a imagem mostra, em frase curta; vazio (`alt=""`) para decoração. Por que: acessibilidade e entendimento da imagem. Sem encher de palavra-chave.
- [ ] Nome de arquivo descritivo: `piso-vinilico-sala-curitiba.webp`, não `IMG_4021.jpg`.
- [ ] Formato moderno (WebP ou AVIF), comprimido, com `width` e `height` no HTML. Detalhes em [velocidade.md](velocidade.md).
- [ ] Foto real do trabalho, da equipe e do local. Banco de imagem genérico não prova experiência.
- [ ] Imagem do topo carrega sem `loading="lazy"`; as demais com.
- [ ] Legenda quando explica um número ou resultado.

## Links internos

- [ ] Âncora **descritiva**: "instalação de piso vinílico", nunca "clique aqui" ou "saiba mais".
- [ ] Cada página de serviço recebe links dos guias do tema; cada guia leva à página do serviço (ver [arquitetura-e-links.md](arquitetura-e-links.md)).
- [ ] Link no corpo do texto, perto do assunto, vale mais que link só no rodapé.
- [ ] 3 a 10 links internos relevantes por página de texto. Não encha.
- [ ] Sem link para página 404, com redirect ou noindex. Como verificar: `scripts/rastreio.py`.

## Dados estruturados

Marque o que está visível na página e só o que for verdade. Tipos, `@id` e exemplos: [dados-estruturados.md](dados-estruturados.md). Gere e valide com `scripts/schema.py`. Nota: o rich result de FAQ é restrito no Google, então não conte com ele para destaque na SERP; o texto de perguntas e respostas ainda ajuda o leitor e as IAs.

## E-E-A-T na página

Experiência, especialidade, autoridade e confiança. O Google não tem nota de E-E-A-T; avalia sinais na página e fora dela.

| Sinal | O que fazer |
|---|---|
| Autor | Nome, cargo, foto e mini bio com link para a página do autor |
| Data | "Publicado em" e "Atualizado em" reais; só atualize quando mudar o conteúdo |
| Fontes | Link para a fonte de cada número ou norma, no texto |
| Experiência real | Foto própria, caso, passo a passo de quem fez, medida do próprio trabalho |
| Página "Sobre" | Quem é a empresa, equipe, registro, endereço, tempo de atuação comprovável |
| Contato | Telefone, e-mail, endereço e horário iguais ao Perfil do Google (NAP) |
| Política | Privacidade, termos, troca e devolução quando houver venda |
| YMYL | Revisão do profissional, com nome e registro (ver [conteudo-com-ia-e-eeat.md](conteudo-com-ia-e-eeat.md)) |

- [ ] Cada artigo tem autor humano identificado. Autor "Equipe" ou "Admin" não prova nada.
- [ ] Nenhuma avaliação, selo, prêmio ou número de clientes sem prova.

## Conteúdo para IA (GEO na página)

As IAs citam blocos que se sustentam sozinhos. Por que: respostas de IA do Google, ChatGPT e Perplexity recortam trechos e a consulta pode se desdobrar em várias buscas (query fan-out). Cada seção deve responder uma pergunta completa.

- [ ] Blocos citáveis: um parágrafo de 40 a 60 palavras por H2, com a resposta no começo.
- [ ] Definições curtas: "X é Y que faz Z".
- [ ] Tabelas HTML para comparar preço, prazo, opções e critérios.
- [ ] Listas numeradas para passos; listas simples para requisitos.
- [ ] Números sempre com fonte e data. Dado externo é marcado como "dado externo".
- [ ] Perguntas reais como H2, com a resposta logo abaixo (cubra as perguntas vizinhas do tema, pois a consulta longa vira várias).
- [ ] Nome da marca, serviço e cidade escritos por extenso, sem depender de imagem.
- [ ] Conteúdo no HTML, sem depender de JavaScript (ver [tecnico.md](tecnico.md)).
- [ ] Medição: `scripts/geo.py` com as perguntas fixas. Veja [geo.md](geo.md).

## Checklist por página

- [ ] Termo principal e intenção definidos, página dona confirmada.
- [ ] Título único, até ~65 caracteres, termo no começo.
- [ ] Descrição única de 70 a 165 caracteres.
- [ ] Um H1; H2 em ordem; perguntas como H2 onde couber.
- [ ] Resposta direta de 40 a 60 palavras no topo.
- [ ] Slug curto e canonical correto.
- [ ] Imagens reais com alt, nome de arquivo e dimensões.
- [ ] Links internos com âncora descritiva, de e para a página dona.
- [ ] Schema válido e igual ao texto visível.
- [ ] Autor, data, fontes e experiência visíveis.
- [ ] Números com fonte, sem superlativo sem prova.
- [ ] CTA claro e evento de conversão medido.
- [ ] `scripts/rastreio.py` sem aviso para a página.
