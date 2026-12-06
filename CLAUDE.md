# CLAUDE.md

repoask: RAG para repositórios de código, com citações `arquivo:linha` e recusa quando a resposta não está no repositório.

## Regras

- Responda em português do Brasil. Código, README e mensagens de commit em inglês.
- Não escreva comentários no código. Nomes claros e funções pequenas.
- `mypy --strict`, ruff e testes passando antes de todo PR (pelo subagente `verificador`).
- Testes sem rede e sem chaves: `HashingEmbedder`, `ExtractiveLLM`, monkeypatch em `post_json`.
- Sem LangChain, LlamaIndex ou banco vetorial gerenciado. Decisão estrutural ganha um ADR em `docs/adr/`.
- Conventional Commits com escopos `ingest`, `retrieval`, `generation`, `evals`, `api`, `cli`, `mcp`. Branch `feat/<tema>`, squash merge; o título do PR vira o commit.
- Mudança em chunking, busca ou prompt exige `repoask eval` antes e depois, com os números no PR.
- Commit, push e PR só quando o autor pedir. Antes de ação irreversível ou fora do repositório, pergunte.
- Antes de mexer num assunto, leia `.claude/gotchas/<assunto>.md` se existir. Correções do autor viram regra pela skill `aprender`.
- `CONTEXT.md` (estado e log de sessões) e `.ai/` (saídas e logs) ficam fora do git.

## Sessão

Uma fase do roadmap por sessão, pela skill `fase`: estado em `CONTEXT.md`, eval antes, implementação com testes, `verificador`, eval depois, revisão, PR com números, log no `CONTEXT.md`.

## Delegação

O Opus decide e escreve o código. Delegue só o que couber numa instrução fechada com critério de pronto verificável (skill `delegar`). O motor é o do Orquestra, pelo atalho `scripts/ia/fluxo.py` (`.\ia` no Windows).

| Pedido | Executor (em ordem) | Como |
| --- | --- | --- |
| Arquitetura, retrieval, prompt, evals, bug difícil, pedido ambíguo | Opus | não delega |
| Localizar código | `explorador` (Haiku) | Agent |
| Lint, tipos, testes, eval gate | `verificador` (Haiku) | Agent |
| Commit, PR, README, ADR de decisão já tomada | Antigravity → `redator` | `ia commit`, `ia pr main`, `ia texto "<pedido>"` |
| Revisão do diff antes de mostrar ao autor | Codex só leitura → Sonnet só leitura | `ia revisar` |
| Ajuste pequeno e totalmente especificado | Codex → Sonnet | `ia pequena "<descrição>"` |

- "delega isso" força a delegação; "faz você" impede. "Usa o <executor>" vira `--executor <nome>`.
- Todo resultado delegado é conferido (`git diff` e `verificador`) antes de chegar ao autor. Diga em uma linha a quem delegou.
- Fallback só por falta de cota; outro erro para a cadeia. O Opus nunca é reserva automática.

## Economia de contexto

- Nunca rode `make check`, `pytest` ou `repoask eval` na conversa nem abra `.ai/logs/`: use o `verificador` e `scripts/ia/eval.sh`.
- Busca no código vai para o `explorador`; leia direto só o arquivo que vai editar. Arquivos grandes, por seção.
- Nunca leia `.repoask/`, `*.npy`, `chunks.jsonl` nem `tests/fixtures/` inteiros.
- Edit em vez de reescrever arquivos. `/clear` entre fases.
