#!/bin/sh
# Copies the skills into ~/.claude/skills. Shows what differs there and stops, unless --force is given.
cd "$(dirname "$0")/skills" || exit 1
to="$HOME/.claude/skills"
for s in *; do
  if [ -d "$to/$s" ] && ! diff -rq -x __pycache__ "$s" "$to/$s" && [ "$1" != "--force" ]; then
    echo "$s is different in $to. Nothing more is copied. Use --force to replace."; exit 1
  fi
  mkdir -p "$to/$s" && cp -R "$s/." "$to/$s/"
done
echo "installed in $to"
