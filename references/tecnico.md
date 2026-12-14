# Técnico: o padrão

Use como checklist de diagnóstico e como critério de saída da implantação. Rode com placar antes e depois (`passa/total`).

## Leitura

- [ ] Cada URL entrega **HTML próprio** com o conteúdo, sem depender de JavaScript. Teste: `curl` da URL e procure o H1 e o primeiro parágrafo no HTML.
- [ ] SPA (React/Vite/Lovable): gere HTML por rota no build (prerender/SSG) ou no servidor (um script que injeta título, canonical, H1 e conteúdo dentro do `#root`). Arquivos de servidor ficam em `public/`, senão o build os perde.
- [ ] Respostas de FAQ e abas estão no HTML (montadas mesmo fechadas).
- [ ] HTML abaixo de ~150 KB.

## Endereço

- [ ] Um host oficial. `http`, `www` ou sem `www`, `mail.` e barra no fim vão ao oficial em **um** 301.
- [ ] Canonical com **host fixo**, nunca o host da requisição (numa rede de sites, isso confirmou a cópia em `mail.`). Canonical igual ao link interno.
- [ ] URL inventada responde **404 de verdade**, não 200 nem redirect para a home.
- [ ] Página que mudou de endereço: 301 para a equivalente; sem equivalente útil, `410`.
- [ ] Filtros e buscas internas vazias com `noindex`; parâmetros (`?cidade=`) com canonical da página limpa.
- [ ] Em migração, manter o slug antigo quando der (um site evitou 386 redirects assim); senão, 301 de toda página com impressão.

## Mapa

- [ ] `sitemap.xml` gerado no build, só com URLs 200 e canônicas, `lastmod` real. Abra o arquivo: já houve sitemap que respondia 200 com erro fatal de PHP no corpo.
- [ ] Sitemap **enviado** no Search Console e citado no `robots.txt` (a sonda lê o Search Console e acusa "nunca enviado"; sem acesso, só avisa).
- [ ] **Toda URL do sitemap dá 200** (sem 301, 404 ou placeholder). Placeholder (`a-confirmar-*`, `teste`, `lorem`) fora do sitemap e sem index.
- [ ] Indexação pedida para home e serviços (cota de cerca de 10 URLs por dia).

## Robôs e IAs

- [ ] `robots.txt` libera por nome: GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, Claude-SearchBot, PerplexityBot, Google-Extended, Applebot-Extended. "Bot que não entra não cita."
- [ ] Conferir CDN e firewall com o user-agent de cada robô (`scripts/sonda.py` faz isso). Uma CDN pode bloquear bots de IA com 403 e trocar o robots.txt do projeto pelo dela; regras antigas no `.htaccess` também (já houve ClaudeBot recebendo 302).
- [ ] `llms.txt` é **opcional e informativo**: não há evidência de que os mecanismos de IA o usem (o Google não o usa para AI Overview); a sonda mostra se existe, mas **fora da nota**. Se fizer, fatos da entidade e serviços, sem URL inventada. Em site multi-tenant, um por domínio.

## Dados estruturados

- [ ] Organization ou LocalBusiness com `@id` fixo (`https://dominio/#empresa`), `alternateName` com as grafias da marca, `founder`, `sameAs` e `hasMap` para o Perfil do Google.
- [ ] Person do fundador ou profissional, ligado por `@id`.
- [ ] Service por página de serviço (`areaServed` onde há atendimento real).
- [ ] FAQPage gerado do texto visível (o resultado rico de FAQ só aparece para sites de governo e saúde desde 2023; o FAQ continua servindo ao entendimento e às IAs), BreadcrumbList, BlogPosting com Organization como autor e datas ISO. Detalhes em [dados-estruturados.md](dados-estruturados.md).
- [ ] Sem endereço real, sem LocalBusiness com endereço.
- [ ] Saúde: MedicalWebPage, MedicalBusiness, Person com registro profissional.

## Página

- [ ] Título único, até ~65 caracteres; descrição de 70 a 165; um H1; alts.
- [ ] Título de listagem no formato "o quê + onde + quantos"; nada de título com lista de palavras.
- [ ] Vocabulário de quem busca, não da empresa (o site usava o termo técnico do setor e a busca usava o termo popular).

## Velocidade

- [ ] Medir LCP no celular **antes** de mexer em layout.
- [ ] Sem vídeo pesado no topo (um site tirou 13,8 MB), imagens comprimidas (2 MB → 113 KB), embed de YouTube só no clique.
- [ ] Cache: HTML sem cache, JS e CSS com hash e `Cache-Control` de 1 ano (`public, max-age=31536000, immutable`). `Cache-Control` ausente em estático com hash é falha; a sonda confere.

## Medição

- [ ] Search Console verificado e GA4 com GTM **antes** de publicar.
- [ ] Eventos: `whatsapp_click`, `generate_lead` (só quando o lead é salvo), `cta_click`.

## Publicação

- [ ] Regra de servidor só vale se estiver em `public/.htaccess` (ou equivalente que vai no build).
- [ ] Página de teste/placeholder no ar e indexável: tire (410 ou `noindex`) e remova dos links.
- [ ] Regra de produção (uma mudança por vez, backup, verificação, reversão) e o que fazer sem o código-fonte: [producao.md](producao.md).
- [ ] Nada sobe sem "pode subir" do dono; conferir a versão ao vivo depois; nada de deploy em base64.
- [ ] Prévia com `noindex`.
