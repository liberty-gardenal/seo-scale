# Ferramentas

Credenciais nunca vão para resposta, nota ou arquivo.

## O que existe (na pasta `scripts/`, só Python 3.9+, sem dependências)

| Para quê | Script | Observação |
|---|---|---|
| Rodar tudo e dar nota por pilar | `seo_scale.py auditar` | Também `comparar`, `relatorio`, `checar` |
| Placar técnico rápido | `sonda.py` | `llms.txt` informativo, fora da nota |
| Rastreio e on-page do site inteiro | `rastreio.py` | Pausa entre requisições; respeita robots.txt |
| Dados estruturados | `schema.py` | Sintaxe, obrigatórios, grafo `@id`, NAP |
| Core Web Vitals e checagem local | `velocidade.py` | Chave opcional `SEO_PSI_KEY`; sem chave pode dar 429 e cai no modo local |
| Search Console: listar, puxar, criar, verificar, sitemap | `gsc.py` | Escritas só com `--confirmar` |
| Análise do Search Console | `oportunidades.py` | JSON do `gsc.py puxar` ou CSV exportado da interface |
| Revisão antes de publicar e planilha de mudanças | `revisar.py` | `texto`, `duplicados`, `planilha` |
| Protocolo de GEO | `geo.py` | Não chama IA: organiza perguntas, rodadas e resumo |
| Estado do projeto em loop | `estado.py` | ver [loop.md](loop.md) |
| Triagem da carteira | `triagem_gsc.py` | CSV de entrada |
| Base comum (rede, HTML, contrato) | `comum.py` | Todo script novo usa o contrato de achados daqui |

Outros: GA4 e GTM pelas ferramentas do projeto; Google Ads por API própria.

## Search Console (`scripts/gsc.py`)

- **Credenciais**, em ordem de prioridade: (1) token salvo por `gsc.py auth`, em `SEO_TOKEN_FILE` (padrão `~/.config/seo-scale/token.json`, com o antigo `~/.config/seo-geo/token.json` aceito se o novo não existir; permissão 600, fora da skill); (2) variáveis `SEO_GOOGLE_CLIENT_ID`, `SEO_GOOGLE_CLIENT_SECRET`, `SEO_GOOGLE_REFRESH_TOKEN`. Para `auth`, `SEO_OAUTH_CLIENT_FILE` aponta o `client_secret.json` de um app OAuth "Desktop" com Search Console API e Site Verification API ativas.
- **Leitura** (`sites`, `puxar`, `inicio`, `sitemap <prop>` sem URL): qualquer das duas credenciais.
- **Escrita** (`criar`, `verificar`, `sitemap <prop> <url>`): exige escopo `webmasters` (criar e verificar também `siteverification`) **e** `--confirmar`. Sem `--confirmar`, o comando mostra o que faria e não escreve nada. Sem escopo de escrita na credencial, falha com `SEM_ESCOPO_ESCRITA`. Regra: nunca rode escrita como teste; um teste já enviou sitemap e criou propriedade de verdade.
- App OAuth em modo "teste" no Google Cloud: o refresh token vence em 7 dias; publique em "produção" para não vencer.
- **Criar não é ter acesso:** `criar` deixa a propriedade "não verificada". Propriedade de domínio pede TXT no DNS; a de prefixo (`--prefixo`) pede meta tag no site (é publicação).
- Cliente que já tinha Search Console em outra conta: verificar por DNS dá o histórico; se nunca teve, os dados começam do zero.
- O `gsc-resumo.md` traz os tipos de aparição que a API devolve; o recorte de respostas de IA da interface, se não vier pela API, entra à mão com print datado.

## Higiene do Search Console

- Padronizar em **propriedade de domínio**; arquivar a de prefixo do mesmo site.
- Conferir o acesso das propriedades de clientes ativos todo mês (numa carteira, algumas propriedades ficaram sem acesso: período cego que ninguém percebeu).
- O número de propriedades monitoradas tem que bater com a lista de clientes de SEO.

## Limites

- Sem ferramenta paga de palavras-chave: volume de busca é estimativa. WebSearch não é o Google: posição se confere no Search Console ou com print datado. PageSpeed pela API pode dar 429; meça LCP no celular pelo navegador.
