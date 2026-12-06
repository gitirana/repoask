#!/usr/bin/env bash
set -uo pipefail

cd "$(dirname "$0")/../.."
mkdir -p .ai/logs

etapas=("$@")
[ ${#etapas[@]} -eq 0 ] && etapas=(lint typecheck test eval)

rodar() {
  case "$1" in
    lint) ruff check . && ruff format --check . ;;
    typecheck) mypy src ;;
    test) pytest -q --cov=repoask --cov-report=term-missing ;;
    eval) repoask index . --out .repoask && repoask eval evals/self.jsonl --index .repoask --llm extractive -k 5 --retrieval-only --min-hit 0.8 ;;
    *) echo "etapa desconhecida: $1"; return 2 ;;
  esac
}

falhou=0
for etapa in "${etapas[@]}"; do
  log=".ai/logs/$etapa.log"
  if rodar "$etapa" >"$log" 2>&1; then
    echo "OK    $etapa"
  else
    falhou=1
    echo "FALHA $etapa (log completo em $log)"
    grep -nE "error|Error|FAILED|failed|assert|would reformat|Found [0-9]+ error|below|[A-Z][0-9]{3} " "$log" | head -n "${LIMITE_LINHAS:-40}"
  fi
done

exit $falhou
