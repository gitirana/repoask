# Contributing

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
make install
```

`make install` also installs the pre-commit hooks: ruff on staged files and a Conventional Commits check on the commit message.

## Workflow

1. Open an issue describing the problem and the eval metric it should move.
2. Branch from `main`: `feat/<topic>`, `fix/<topic>`, `docs/<topic>`.
3. Run `make check` (lint, type check, tests with coverage, retrieval eval gate).
4. Open a pull request whose title is a Conventional Commit; it becomes the squash commit.

## Commit messages

```
<type>(<optional scope>): <description>

feat(retrieval): add cross-encoder reranking
fix(ingest): keep line numbers after code fences
docs: document eval dataset format
```

Types: `feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`, `revert`. A `feat` bumps the minor version and a `fix` the patch version; `BREAKING CHANGE:` in the footer bumps the major. Releases and `CHANGELOG.md` are produced by release-please from these messages.

## Changing retrieval or prompts

Any change to chunking, retrieval or prompts must include the before and after output of `repoask eval` in the pull request. Add questions to `evals/` when you fix a failure, so it cannot regress.
