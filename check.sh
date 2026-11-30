#!/bin/sh
# Runs the self-check of every script that has one (invented data only). Needs Python 3 and Pillow.
cd "$(dirname "$0")" && export PYTHONDONTWRITEBYTECODE=1 || exit 1
for f in $(grep -l -e '--check' skills/*/scripts/*.py); do
  printf '%s: ' "$f"; python3 "$f" --check || exit 1
done
