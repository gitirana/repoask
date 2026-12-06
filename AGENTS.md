# AGENTS.md

Instruções para o Codex no repoask, um RAG para repositórios de código em Python. O Codex faz revisão e ajustes pequenos; arquitetura, retrieval, prompts e evals ficam com o Claude.

- Python 3.11+, `mypy --strict` e ruff. Sem comentários no código; siga o estilo do arquivo: nomes em inglês, funções curtas, tipos explícitos.
- Testes sem rede e sem chaves (`HashingEmbedder`, `ExtractiveLLM`, monkeypatch em `post_json`).
- Não adicione dependências. Não mexa em `.claude/`, `scripts/ia/`, `CLAUDE.md` nem em `evals/*.jsonl`, a menos que a tarefa peça.
- Verificação: `bash scripts/ia/verificar.sh`. Só conclua com todas as etapas OK.
- Não faça commit, push nem PR. Se a tarefa exigir mudar chunking, busca, prompt ou dataset de eval, pare e diga que é tarefa para o Claude.
- Antes de mexer num assunto, leia `.claude/gotchas/<assunto>.md` se existir.
- Revisão: aponte só problemas reais (bug, regressão, caso não tratado, teste ausente), no formato `- arquivo:linha: problema`.
