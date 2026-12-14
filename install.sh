#!/usr/bin/env bash
# Instala o SEO Scale como skill do Claude Code: cria um link simbólico em ~/.claude/skills/seo-scale.
# Uso: ./install.sh            (link para esta pasta; um git pull atualiza a skill)
#      ./install.sh --copiar   (copia em vez de linkar)
set -euo pipefail
ORIGEM="$(cd "$(dirname "$0")" && pwd)"
DESTINO="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}/seo-scale"

python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || {
  echo "Precisa de Python 3.9 ou mais novo." >&2; exit 1; }

mkdir -p "$(dirname "$DESTINO")"
if [ -e "$DESTINO" ] || [ -L "$DESTINO" ]; then
  if [ -L "$DESTINO" ] && [ "$(readlink "$DESTINO")" = "$ORIGEM" ]; then
    echo "Já instalado: $DESTINO -> $ORIGEM"; exit 0
  fi
  BACKUP="$DESTINO.bak-$(date +%Y%m%d-%H%M%S)"
  mv "$DESTINO" "$BACKUP"
  echo "Instalação anterior movida para $BACKUP"
fi

if [ "${1:-}" = "--copiar" ]; then
  cp -R "$ORIGEM" "$DESTINO"
  rm -rf "$DESTINO/.git"
  echo "Copiado para $DESTINO"
else
  ln -s "$ORIGEM" "$DESTINO"
  echo "Link criado: $DESTINO -> $ORIGEM"
fi
python3 "$DESTINO/scripts/seo_scale.py" checar || true
