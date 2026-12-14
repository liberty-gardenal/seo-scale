# IA/GEO: aparecer na resposta das IAs

## Prioridade honesta

1. **Deixar os bots entrarem.** Bot que não entra não cita. Robots, CDN e `.htaccess` (ver [tecnico.md](tecnico.md)).
2. **Página legível e citável.** HTML por página, resposta direta no topo, tabelas, schema com `@id`.
3. **Entidade consistente.** Mesmo nome, mesma descrição curta, mesmo telefone e endereço no site, no Perfil do Google, nas redes e nos diretórios. Uma bio idêntica do fundador em todo lugar.
4. **Menções de fora.** Sinal de terceiros pesa mais que backlink: em pesquisas externas, menções de marca correlacionam 0,664 com presença em IA, contra 0,218 dos backlinks (dado de pesquisa externa, não medido por nós).
5. **`llms.txt`**: opcional e informativo; sem evidência de que as IAs o usem, não entra na nota da sonda.

Caminho da autoridade: **dado próprio, citação de terceiros e consistência.**

## Medição (o protocolo das perguntas fixas)

- **5 perguntas fixas** que o cliente do cliente faria. Escolha na Estrutura inicial e **nunca troque**: são as mesmas todo mês, senão não há comparação.
- **Motores:** ChatGPT, Gemini, Perplexity e o resumo de IA do Google (AI Overview).
- **Registre por pergunta e motor:** a marca aparece? em que posição? ao lado de quem? qual página foi citada? Cole a resposta real com data.
- **Repetição:** cada pergunta é feita **3 vezes por mecanismo em cada medição** (as respostas de IA variam de uma execução para outra). Registre as 3; a marca "aparece" quando está em quantas das 3. O resultado mostra **tendência, não prova**; nunca vire número exato em promessa ou case.
- **Cadência:** dia 0, depois todo mês, no relatório.
- **Search Console:** mostra o desempenho do site nas respostas de IA do Google. Registre no relatório mensal junto das perguntas.
- **Sinais de apoio:** buscas pela marca no Search Console, acessos de user-agent de IA no log do servidor, visitas vindas de chatgpt.com, perplexity.ai e similares no GA4.

### Modelos de pergunta

Troque os campos e fixe a lista na linha de base:

- "Qual a melhor empresa de {serviço} em {cidade}?"
- "Quem é {marca}?" e "O que a {marca} faz?"
- "{marca} é confiável? Quais as avaliações?"
- "Quanto custa {serviço} em {cidade}?"
- "Quem é especialista em {serviço} no Brasil?"

## Planilha de registro

| Data | Pergunta | Motor | Repetição (1 a 3) | Marca aparece? | Posição | Citou quem junto | Página citada | Print |
|---|---|---|---|---|---|---|---|---|

## O que nunca dizer

"Vamos colocar você no ChatGPT", "primeiro lugar nas IAs", "indexação garantida". A frase certa: medimos todo mês as mesmas perguntas e mostramos o antes e o depois. Ver [promessas.md](promessas.md).

## Caso que prova o método

Um serviço financeiro B2B em nicho local chegou ao primeiro lugar para o termo de fundo de funil com cidade em 3 meses (ver [casos.md](casos.md)): página dona do termo, entidade consistente e resposta direta. Para mostrar a prospect, use o print datado.
