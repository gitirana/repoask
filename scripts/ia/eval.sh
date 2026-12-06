#!/usr/bin/env bash
set -uo pipefail

cd "$(dirname "$0")/../.."
rotulo="${1:?uso: eval.sh <rotulo> [dataset] [opções do repoask eval]}"
dataset="${2:-evals/self.jsonl}"
shift $(( $# >= 2 ? 2 : 1 ))
opcoes=("$@")
[ ${#opcoes[@]} -eq 0 ] && opcoes=(--llm extractive -k 5 --retrieval-only)

mkdir -p .ai/evals
saida=".ai/evals/$rotulo.json"
repoask index . --out .repoask >/dev/null 2>".ai/evals/$rotulo.err" || { cat ".ai/evals/$rotulo.err"; exit 1; }
repoask eval "$dataset" --index .repoask "${opcoes[@]}" >"$saida" 2>>".ai/evals/$rotulo.err" || { tail -n 20 ".ai/evals/$rotulo.err"; exit 1; }
printf '%s %s\n' "$dataset" "${opcoes[*]}" >"$saida.cmd"
cat "$saida"
