# Changelog

## 1.0.0 · 2026-12-14

Primeira versão do SEO Scale, a partir do método SEO + GEO usado em sites de clientes.

- `seo_scale.py`: orquestrador (`auditar`, `comparar`, `relatorio`, `checar`) com nota geral e por pilar, `00-auditoria.md` e `backlog.csv` priorizado.
- Novos analisadores: `rastreio.py` (site inteiro), `schema.py` (dados estruturados), `velocidade.py` (Core Web Vitals), `oportunidades.py` (Search Console), `revisar.py` (antes de publicar), `geo.py` (protocolo de perguntas fixas).
- `comum.py`: contrato único de achados (pilar, gravidade, estado, evidência, correção, esforço).
- `sonda.py` no contrato comum; `gsc.py` puxa consulta × página e janelas de 28 dias.
- Referências novas: indexação, dados estruturados, velocidade, plataformas, internacional, migração, pesquisa de palavras, on-page, arquitetura e links, conteúdo com IA e E-E-A-T, e-commerce.
- Checklist mestre de auditoria, modelos de JSON-LD e de servidor (`.htaccess`, nginx, robots.txt, llms.txt), brief de página.
- Casos novos (generalizados): três clínicas e um serviço residencial nos EUA.
- Testes com servidor local e CI (Python 3.9 e 3.12).
