#!/usr/bin/env bash
# ship-clean.sh: find Python bytecode in the SourceCheck tree and (optionally) move it aside.
# It never deletes anything. Run tests as: python3 -B -m unittest discover -s tests -v
# usage: scripts/ship-clean.sh [ROOT]                 -> list only
#        scripts/ship-clean.sh [ROOT] --move-aside DIR -> move found items into DIR
set -u
ROOT="${1:-.}"
MODE="${2:-}"
DEST="${3:-}"
found=$(find "$ROOT" \( -name '__pycache__' -o -name '*.pyc' \) -print)
if [ -z "$found" ]; then
  echo "ship-clean: no bytecode found under $ROOT"
  exit 0
fi
echo "ship-clean: bytecode found:"
echo "$found"
if [ "$MODE" != "--move-aside" ]; then
  echo "ship-clean: list only. Use --move-aside DIR to move it."
  exit 1
fi
if [ -z "$DEST" ]; then
  echo "ship-clean: ERROR --move-aside needs a destination folder" >&2
  exit 2
fi
mkdir -p "$DEST"
n=0
while IFS= read -r item; do
  [ -e "$item" ] || continue
  n=$((n + 1))
  mv "$item" "$DEST/$n-$(basename "$item")"
done <<< "$found"
echo "ship-clean: moved $n item(s) to $DEST"
