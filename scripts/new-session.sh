#!/usr/bin/env bash
# Crea un worktree para una sesión de trabajo.
# Uso: scripts/new-session.sh <s0|s1|s2|s3|s4>
set -euo pipefail

case "${1:-}" in
  s0) slug=s0-foundation; doc="docs/PLAN.md §4 (Fase 0)" ;;
  s1) slug=s1-tools;      doc=docs/sessions/S1-tools.md ;;
  s2) slug=s2-agent;      doc=docs/sessions/S2-agent.md ;;
  s3) slug=s3-api;        doc=docs/sessions/S3-api.md ;;
  s4) slug=s4-frontend;   doc=docs/sessions/S4-frontend.md ;;
  *) echo "Uso: $0 <s0|s1|s2|s3|s4>" >&2; exit 1 ;;
esac

common="$(git rev-parse --path-format=absolute --git-common-dir)"
root="$(dirname "$common")"            # clon principal (aunque se ejecute desde un worktree)
dir="$(dirname "$root")/$(basename "$root")-$1"
branch="feature/$slug"

git -C "$root" fetch origin --prune

if [ -e "$dir" ]; then
  echo "Ya existe $dir"
elif git -C "$root" show-ref --verify --quiet "refs/heads/$branch"; then
  git -C "$root" worktree add "$dir" "$branch"
elif git -C "$root" show-ref --verify --quiet "refs/remotes/origin/$branch"; then
  git -C "$root" worktree add --track -b "$branch" "$dir" "origin/$branch"
else
  git -C "$root" worktree add --no-track -b "$branch" "$dir" origin/develop
fi

if [ -f "$root/.env" ]; then
  ln -sf "$root/.env" "$dir/.env"
else
  echo "Aviso: no existe $root/.env (créalo desde .env.example cuando esté disponible y vuelve a correr este script)."
fi

echo
echo "Listo: $dir  (rama $branch)"
echo "  cd $dir && claude"
echo "  Pega: \"Lee $doc y ejecútalo.\""
