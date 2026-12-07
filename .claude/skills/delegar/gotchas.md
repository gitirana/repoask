# Armadilhas da delegação

- O fallback só ocorre com sinal de cota na saída; outro erro para a cadeia de propósito, para não gastar um modelo mais caro com um problema real (Buffd).
- O Antigravity roda sem `--dangerously-skip-permissions`: os prompts já trazem diff e arquivos embutidos, então ele não precisa de ferramenta. Se travar pedindo permissão, use `--executor redator` (revisão do PR 12).
- `scripts/ia/indexar.sh` indexa só os arquivos do git (rastreados e novos não ignorados), como no CI; `.ai/` e `.repoask/` nunca entram nas evals (revisão do PR 12).
- O motor vem do Orquestra: o `fluxo.py` o acha pela variável `ORQUESTRA` ou por `~/.orquestra/instalacao.json` (Orquestra).
