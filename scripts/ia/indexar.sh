#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/../.."
destino="${1:-.repoask}"
copia="$(mktemp -d)"
trap 'rm -rf "$copia"' EXIT

git ls-files -z -co --exclude-standard | tar --null -T - --ignore-failed-read -cf - 2>/dev/null | tar -xf - -C "$copia"
repoask index "$copia" --out "$destino"
