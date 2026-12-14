# Mudar um site em produção

## 1. Descubra onde está o código-fonte

Antes de propor qualquer edição: repositório, pasta local, CMS, hospedagem. Pergunte quem publica.

- **Com a fonte:** edite na fonte, faça o build, publique pelo caminho normal do cliente. Regra de servidor só vale se estiver no que vai no build (`public/.htaccess` ou equivalente).
- **Sem a fonte:** aplique **só o que vive no servidor**: `.htaccess`, `robots.txt`, `sitemap.xml`, cabeçalhos (`Cache-Control`, `X-Robots-Tag`). Títulos, descrições, textos, schema e links internos **não** se editam no HTML publicado; vão como **lista para quem tem a fonte** (URL | campo | valor atual | valor novo | motivo). Edição direta de HTML gerado some no próximo build.

## 2. Regra de produção

1. **Uma mudança por vez.** Nunca duas regras no mesmo envio: se algo quebrar, você sabe qual foi.
2. **Backup antes**, fora do docroot e datado (`<projeto>/_backup-seo-<AAAA-MM-DD>/`), com os arquivos originais byte a byte. Segredo e `.env` nunca no backup versionado.
3. **Reversão escrita antes de aplicar**: o comando ou o arquivo que desfaz, e em quanto tempo.
4. Aplique e **verifique byte a byte** (`cmp` ou `shasum` do arquivo remoto baixado contra o local) **e por `curl -sIL`** (status, `Location`, número de saltos, cabeçalho novo).
5. Redirect de host: teste as **4 variantes** (`http://x`, `http://www.x`, `https://x`, `https://www.x`) e uma URL interna com e sem barra final. Meta: 1 salto até o host oficial, sem loop. Atrás de proxy (nginx na frente do Apache), confirme que o Apache enxerga `HTTPS=on` antes de forçar https.
6. Rode a `sonda.py` depois e compare com a de antes (`sonda-antes.json` x `sonda-depois.json`).
7. Registre em `04-mudancas-aplicadas.md` (o que, quando, backup, verificação, reversão, resultado).
8. Autorização: nada sobe sem o "pode subir" de quem manda no site do cliente. Mudança em CDN, DNS ou Perfil do Google vira instrução para o responsável.

## 3. Exemplos de mudança segura

301 de `http` e `www` para o host oficial; 301 de link quebrado; `X-Robots-Tag: noindex` na LP de anúncio; `/obrigado/` desbloqueado no `robots.txt`; post de teste respondendo 410. Cada uma pode ser desfeita restaurando o backup do `.htaccess`/`robots.txt`.

## Site exportado (Next.js e afins) sem o código-fonte
- Título/description: mudar no `<head>`, no payload RSC inline e no `index.txt`, só nos contextos de metadata; trocar só o `<head>` faz a hidratação voltar o texto antigo. Conferir com navegador headless após a hidratação. Script idempotente, para reaplicar após cada deploy do site.
- Corpo de página exportada: não editar à mão (hidratação reverte). Página nova: servir à parte (PHP/HTML com o CSS e a `class` de fontes da `<html>` da home), fora do pacote do export.
- CMS/API com chave guardada só no servidor: proxy temporário no próprio servidor (nome e segredo aleatórios, 404 sem segredo), apagado no fim com 404 conferido; a chave não sai do servidor.
- Texto gerado em lote: procurar parágrafos idênticos entre páginas antes de publicar (enchimento para bater contagem de palavras vira conteúdo duplicado).
