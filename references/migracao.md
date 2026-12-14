# Migração sem perder o que já ranqueia

Use antes de trocar domínio, plataforma, estrutura de URL ou protocolo (http para https). Migração mal feita é a maior perda de tráfego evitável. Aplique junto da regra de produção em [producao.md](producao.md).

## Tipos e risco

| Tipo | O que muda | Risco | Cuidado central |
|---|---|---|---|
| HTTPS | Protocolo | Baixo | 301 http para https em um salto, canonical e sitemap em https |
| Estrutura de URL | Caminhos | Médio | Mapa 1:1 e 301 de toda página com impressão |
| Plataforma | CMS ou código; URLs podem ficar iguais | Médio a alto | Manter slugs, título, H1 e conteúdo; conferir HTML renderizado |
| Domínio | Host inteiro | Alto | Mudança de endereço, 301 por página, sem mudar mais nada junto |

Regra: mude uma coisa por vez. Troque domínio e redesenhe o site em etapas, não juntos. Por quê: se o tráfego cair, você sabe a causa.

## Antes: inventário

- [ ] **Search Console:** exporte Desempenho por página, 16 meses, com cliques e impressões (`scripts/gsc.py puxar`). Página com impressão é página que vale preservar.
- [ ] **Sitemap atual:** todas as URLs declaradas.
- [ ] **Rastreio do site:** `scripts/rastreio.py` lista o que existe, com status, título, canonical e links.
- [ ] **Links externos:** páginas com backlink (Search Console > Links). Essas não podem quebrar.
- [ ] **Google Analytics:** páginas que geram lead, mesmo sem tráfego orgânico.
- [ ] Junte as quatro listas numa planilha: URL antiga | impressões | cliques | backlink | lead | URL nova | ação.
- [ ] Guarde `sonda-antes.json` e o placar atual como linha de base.

## O mapa de redirects

- [ ] **1:1:** cada URL antiga vai para a equivalente mais próxima em conteúdo. Equivalência de assunto, não de hierarquia.
- [ ] **301**, permanente. 302 só para o que volta.
- [ ] **Um salto:** antiga para final, sem cadeia (`antiga > intermediária > nova`). Cadeias perdem sinal e tempo. Teste: `curl -sIL` conta os saltos.
- [ ] **Nada de redirect em massa para a home.** O Google trata como soft 404. Sem equivalente útil, use 410.
- [ ] **Mantenha o slug quando der.** Um site evitou 386 redirects assim ([tecnico.md](tecnico.md)).
- [ ] **410 Gone** para o que morre de propósito (post de teste, página sem demanda, produto descontinuado sem substituto). 410 sai do índice mais rápido que 404.
- [ ] **Parâmetros e barra final:** trate as variantes (`/x`, `/x/`, `?utm_`) no mesmo mapa.
- [ ] Redirect vive por pelo menos 1 ano; para domínio, enquanto houver tráfego ou backlink.
- Onde escrever: [htaccess-seo.conf](../templates/servidor/htaccess-seo.conf), [nginx-seo.conf](../templates/servidor/nginx-seo.conf) ou o painel da plataforma. Teste o mapa inteiro em lote com `curl -s -o /dev/null -w "%{http_code} %{redirect_url}\n" <url>` por linha.

## Pré-checklist (no ambiente novo, ainda sem DNS trocado)

- [ ] Ambiente novo com `noindex` e bloqueio por senha ou por IP. **Lembrete para tirar no dia 0.**
- [ ] Cada URL do mapa responde 200 no novo (teste por `hosts` local ou `--resolve` do curl).
- [ ] Título, descrição, H1, conteúdo e schema equivalentes ou melhores; link interno com a estrutura nova.
- [ ] Canonical, sitemap e `robots.txt` apontando para o host novo.
- [ ] 404 de verdade para URL inventada ([plataformas.md](plataformas.md) para SPA).
- [ ] Search Console do domínio novo verificado (propriedade de domínio por DNS) **antes** da virada.
- [ ] GA4 e GTM no novo, eventos de lead testados.
- [ ] Redirects testados, `sonda.py` rodada no novo.
- [ ] Reversão escrita (abaixo) e janela de virada com menor tráfego, nunca sexta à tarde.
- [ ] Atualize os links das fontes que você controla: Perfil do Google, redes sociais, e-mails, anúncios, diretórios, parceiros.

## Mudança de domínio: o passo do Search Console

- [ ] Propriedade do domínio antigo **e** do novo verificadas, na mesma conta.
- [ ] 301 por página funcionando antes de usar a ferramenta.
- [ ] Search Console > Configurações > **Mudança de endereço**: escolha o domínio novo. A ferramenta serve para troca de domínio ou subdomínio, não para mudança de caminho dentro do mesmo domínio.
- [ ] Mantenha a propriedade antiga e o domínio antigo (registro e DNS) por pelo menos 180 dias; renove o domínio velho enquanto houver tráfego ou backlink.
- [ ] Peça aos parceiros com os backlinks mais fortes que atualizem o link para o novo endereço.
- [ ] Não deixe o site velho no ar com o mesmo conteúdo: ou redireciona ou sai.

## O que conferir: dia 0, 1, 7, 30

| Quando | Conferir | Como |
|---|---|---|
| Dia 0 (virada) | Remova `noindex` e senha do novo. DNS e HTTPS válidos nas 4 variantes de host | `curl -sIL` nas 4 variantes; `grep -i noindex` no HTML e no cabeçalho |
| Dia 0 | `robots.txt` liberado, sitemap novo enviado, mapa de redirects respondendo 301 em uma amostra de 20 URLs com impressão | `scripts/sonda.py`, `gsc.py sitemap` |
| Dia 0 | Formulários, WhatsApp e eventos do GA4 gerando lead | Faça um teste real |
| Dia 1 | Inspeção de URL da home e dos 5 serviços; pedido de indexação (cota ~10/dia) | Search Console |
| Dia 1 | Erros 404 e 5xx no log do servidor | Log; Relatório de estatísticas de rastreamento |
| Dia 7 | Relatório "Páginas": URLs novas indexando, "Página com redirecionamento" subindo no antigo | Search Console ([indexacao.md](indexacao.md)) |
| Dia 7 | Cliques e impressões por página do novo contra a base de 28 dias antes | Desempenho |
| Dia 7 | 404 novos com impressão: faltou redirect | Relatório "Não encontrada (404)" |
| Dia 30 | Tráfego orgânico contra a linha de base; páginas que perderam posição | Desempenho em 28 dias x 28 anteriores |
| Dia 30 | Cadeias de redirect, canonical, sitemap só com 200 | `scripts/rastreio.py`, `scripts/seo_scale.py auditar` |

Esperado: oscilação nas primeiras semanas. Queda que passa de 30 dias, ou página de topo que sumiu, é erro a corrigir. Troca de domínio costuma levar semanas ou meses para estabilizar. Não prometa prazo ([promessas.md](promessas.md)).

## Reversão

Escreva antes de virar.

- [ ] Backup do site antigo, do banco e dos arquivos de servidor, datado, fora do docroot.
- [ ] Anote o valor do DNS antigo e o TTL. Baixe o TTL para 300 s no dia anterior para a virada e a volta serem rápidas.
- [ ] Defina o gatilho: 5xx em massa, formulário parado, ou página de topo com 404 sem correção em horas.
- [ ] Voltar é restaurar o DNS e o `.htaccess`/nginx antigos. Se o Google já recebeu a mudança de endereço, reverter também tem custo: avalie corrigir em vez de voltar.
- [ ] Registre em `04-mudancas-aplicadas.md`: o que mudou, quando, a verificação e o resultado.

## Erros comuns

| Erro | Efeito | Prevenção |
|---|---|---|
| `noindex` do ambiente de teste vai para produção | Site some do Google | Item fixo no checklist do dia 0 |
| Todas as URLs antigas para a home | Soft 404, perda de posição | Mapa 1:1 e 410 |
| Redirect só da home | Páginas internas viram 404 | Mapa completo |
| Mudar domínio, URLs e conteúdo juntos | Não dá para achar a causa | Uma mudança por vez |
| Esquecer subdomínios e variantes `www` | Cópias duplicadas | Teste as 4 variantes |
| Sitemap antigo ainda enviado | Google rastreia URL morta | Troque o sitemap |
| Domínio antigo expirou | Perda dos backlinks | Renove por pelo menos 1 ano |
| Canonical ainda no host antigo | Sinal contraditório | Confira em lote com o rastreio |
