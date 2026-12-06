# repoask: vision and requirements

This document records why repoask exists, what it must do, and where it is going. Current session state lives in a local, untracked `CONTEXT.md`; this file holds the *why* and the *destination*.

## 1. Summary

repoask is a Retrieval-Augmented Generation (RAG) tool for code repositories. It indexes specs, READMEs, ADRs and source code and answers natural-language questions. Every claim in an answer carries a verifiable citation in the form `path:start-end`. When the answer is not in the repository, repoask says so instead of making something up.

Example:

> **Question:** "How long does a session last without activity?"
> **Answer:** "Sessions expire after 30 minutes of inactivity [1], enforced by `SESSION_TIMEOUT` in `Session.is_expired` [2]."
> `specs/001-auth/spec.md:1-12` · `src/auth/session.py:1-12`

## 2. Problem

In projects built with AI-assisted, spec-driven development (for example GitHub SpecKit), intent is scattered across specs, plans, ADRs, READMEs and code. Common questions are expensive to answer:

- "What does the spec say about X, and does the code actually do it?"
- "Where is the retry rule defined?"
- "Why did we choose Y?" (it is in some ADR)
- "Has this been implemented, or only specified?"

A coding agent that receives the whole repository as context spends many tokens and makes more mistakes. repoask returns only the relevant excerpts, with citations. It serves both people and agents (through MCP in the final version).

## 3. What repoask does today (v0.1.0)

### 3.1 Features

- **Ingestion:** walks the repository, skips folders such as `node_modules`, `.git`, `build` and `.venv`, and reads Markdown (3 extensions) and code or config files (20 extensions).
- **Line-preserving chunking:**
  - Markdown is split by heading, ignoring `#` inside code fences.
  - Code is split into overlapping line windows (60 lines, 10 of overlap).
  - Each chunk stores `path`, `start_line`, `end_line`, `heading` and a stable id (hash of `path:start:end`).
- **Lexical retrieval (BM25):** identifier-aware tokenization. `SESSION_TIMEOUT` and `isExpired` become `session`, `timeout` and `expired`. English and Portuguese stopwords.
- **Dense retrieval:** an `Embedder` interface with two implementations:
  - `VoyageEmbedder` (`voyage-code-3`), for real quality;
  - `HashingEmbedder`, offline and deterministic, for tests and CI without an API key.
- **Hybrid retrieval:** BM25 and dense results fused with Reciprocal Rank Fusion (ADR 0001).
- **Persisted index:** `chunks.jsonl` + `vectors.npy`, exact search in NumPy, no vector database (ADR 0002).
- **Cited generation:** the model receives numbered blocks `[1]..[k]`, must cite every claim and must abstain when the context does not answer. `[n]` citations are mapped back to `path:line`.
- **LLM behind an `LLM` interface:**
  - `ClaudeLLM`, on the Messages API with retry and backoff for 429/5xx;
  - `ExtractiveLLM`, an offline baseline.
- **Evaluation:** JSONL datasets. Metrics are described in section 6.
- **Interfaces:** CLI (`repoask index | ask | eval | serve`) and a FastAPI app (`GET /health`, `POST /ask`).

### 3.2 Engineering

- 24 tests passing, with no network and no API keys.
- `ruff` (lint and format) and `mypy --strict` clean. No comments in code, by project convention.
- **CI on GitHub Actions:**
  - lint and type check (Python 3.12);
  - tests on Python 3.11, 3.12 and 3.13 with at least 80% coverage;
  - an eval gate that fails if hit@5 drops below 0.8;
  - Docker build.
- PR titles validated against Conventional Commits. release-please generates versions and the changelog. Dependabot keeps dependencies current.
- Pre-commit with ruff and commit message validation.
- Documentation: README with an eval table, `docs/architecture.md`, ADRs, CONTRIBUTING, and issue and PR templates.

### 3.3 Baseline numbers

Dataset `evals/self.jsonl` (12 questions about repoask itself), hashing embedder, k=5:

| Retrieval | hit@5 | recall@5 | MRR@5 |
|---|---|---|---|
| BM25 | 0.917 | 0.917 | 0.653 |
| Dense (hashing) | 0.833 | 0.833 | 0.681 |
| Hybrid (RRF) | 0.917 | 0.917 | 0.674 |

Not yet measured: results with Voyage + Claude, and answer metrics with a real model.

## 4. Requirements

### 4.1 Functional requirements

1. **FR01:** index any local repository from its folder path.
2. **FR02:** answer questions in English and Portuguese.
3. **FR03:** every factual claim in an answer has a `path:line` citation.
4. **FR04:** explicitly abstain when the answer is not in the repository.
5. **FR05:** distinguish intent (specs, ADRs, docs) from behavior (code) and point out when they disagree.
6. **FR06:** let the user choose the retrieval mode (bm25, dense, hybrid) and the embedding and LLM providers.
7. **FR07:** run reproducible evaluations from versioned datasets.
8. **FR08:** expose queries through the CLI, an HTTP API and, in the final version, an MCP tool for agents.
9. **FR09:** reindex only what changed since the last index (final version).
10. **FR10:** record per question: latency per stage, tokens, estimated cost and sources used.

### 4.2 Non-functional requirements

1. **NFR01 Verifiability:** every citation points to lines that exist in the indexed repository.
2. **NFR02 Testability:** tests never depend on the network or on keys; providers sit behind interfaces.
3. **NFR03 Code quality:** full typing (`mypy --strict`), clean lint and no comments in code.
4. **NFR04 Measured quality:** no change to chunking, retrieval or prompts lands without before and after evals in the PR.
5. **NFR05 Cost:** use the cheapest model that reaches the target quality, and record tokens and cost.
6. **NFR06 Minimal dependencies:** no heavy frameworks (e.g. LangChain); every piece must be small enough to explain.
7. **NFR07 Performance:** p50 answer time of at most 3 s with Claude Haiku on a medium repository (up to ~20k chunks).
8. **NFR08 Security:** indexed content is treated as data, never as instructions (protection against prompt injection in READMEs or comments). No keys in code or logs.
9. **NFR09 Portability:** runs with `pip install` or Docker on Linux, macOS and Windows.
10. **NFR10 Documentation:** a README that can be skimmed in under 30 seconds, with decisions, trade-offs and limitations stated explicitly.

## 5. Final version (v1.0)

### 5.1 Vision

A **context engine for repositories**, used by people (CLI, web) and by coding agents (MCP). It answers with verifiable sources and has publicly measured quality. In practice, the tool a spec-driven, agent-based workflow would use to give agents lean, relevant context.

### 5.2 v1.0 capabilities

- **Syntax-aware chunking** with tree-sitter: whole functions, classes and methods, with the symbol as metadata (`Session.is_expired`). Line windows remain as a fallback.
- **Reranking** with a cross-encoder or Voyage rerank over the hybrid candidates, with the MRR gain documented.
- **Spec awareness:** recognizes the SpecKit layout (`specs/NNN-*/spec.md`, `plan.md`, `tasks.md`) and tags chunks as *intent* or *implementation*. Answers separate "what was specified" from "what is implemented".
- **Incremental indexing** via `git diff`, reusing stable chunk ids.
- **MCP server** with `ask_repo`, `search_repo` and `get_chunk` tools, so Claude Code and other agents can query repoask instead of reading whole files.
- **Observability:** a JSON log per question, a `repoask stats` command (p50/p95 latency, tokens and cost per model) and a versioned eval report for each release.
- **Guardrails:**
  - size limits;
  - detection of suspicious instructions in indexed content;
  - per-stage timeouts;
  - model fallback when quota runs out.
- **Hosted demo:** a public API with an example repository indexed and a simple Q&A page, linked from the top of the README.
- **Evaluation datasets:**
  - `self.jsonl`, about repoask itself;
  - a dataset of 25 to 40 questions about a real SpecKit project (buffd), mixing spec and code, including unanswerable questions;
  - `sample_repo.jsonl`, over the fixture repository in `tests/fixtures/sample_repo/`.

### 5.3 v1.0 target metrics

Targets with Voyage + reranker + Claude, to be confirmed after the first real benchmark:

| Metric | Target |
|---|---|
| hit@5 (retrieval) | ≥ 0.95 |
| MRR@5 | ≥ 0.80 |
| Answers with a valid citation | ≥ 0.95 |
| Citation precision | ≥ 0.90 |
| Correct abstention on unanswerable questions | ≥ 0.90 |
| Faithfulness (LLM judge, normalized) | ≥ 0.85 |
| p50 latency (medium repository, up to ~20k chunks) | ≤ 3 s |
| Average cost per question | published in the README |

## 6. How quality is measured

Each eval case is one JSONL line:

```json
{"question": "...", "expected_paths": ["src/..."], "must_include": ["..."], "answerable": true}
```

- **Retrieval:** `hit@k`, `recall@k` and `MRR@k`, always comparing BM25, dense and hybrid side by side.
- **Answers:**
  - `cited`: the answer has a valid citation;
  - `citation_precision`: citations point to the expected files;
  - `keyword_recall`: required facts appear in the answer;
  - `false_abstention`: the system abstained when an answer existed;
  - `correct_abstention`: the system abstained when no answer existed;
  - `faithfulness`: an LLM judge scores from 1 to 5 how well the claims are supported by the context.
- **Operations:** p50 latency and average tokens per question.
- **Golden rule:** every fixed bug becomes a new question in the dataset, so it does not come back.

## 7. Architecture

```text
Repository -> Ingestion (chunks with lines) -> Index (BM25 + vectors)
Question -> BM25 top-N + dense top-N -> RRF -> [reranker] -> top-k numbered blocks
         -> LLM (cite or abstain) -> answer + path:line citations + usage (tokens, latency)
```

| Module | Responsibility |
|---|---|
| `ingest` | repository walk and line-preserving chunking |
| `text` | identifier-aware tokenization |
| `bm25` | lexical retrieval |
| `embeddings` | `Embedder` interface (Voyage, hashing) |
| `index` | persistence and exact dense search |
| `retrieve` | hybrid fusion (RRF) |
| `generate` | prompt, `LLM` interface (Claude, extractive), citation extraction |
| `pipeline` | orchestrates retrieval -> generation -> answer |
| `evals` | metrics and LLM judge |
| `http` | HTTP client with retry and backoff |
| `api`, `cli` | user-facing interfaces |

Recorded decisions:

- **ADR 0001:** hybrid retrieval with RRF.
- **ADR 0002:** exact search without a vector database.

Every new structural decision gets an ADR.

## 8. Out of scope

- Not a general-purpose chatbot, nor a coding assistant that edits files.
- No model fine-tuning.
- No dependency on LangChain, LlamaIndex or a managed vector database. Simplicity and explainability are part of the goal.
- No multi-repository indexing in v1.0. That comes later, behind the `Index` interface.
- Code is never stored or sent anywhere other than the chosen embedding and LLM providers.

## 9. Roadmap

One work session per item. Each item starts with evals and ends with a PR and numbers.

| Phase | Deliverable | Acceptance criteria |
|---|---|---|
| 1 | Real benchmark with Voyage + Claude + judge | full table in the README, with cost and latency |
| 2 | buffd dataset (25–40 questions) | published in `evals/` and included in retrieval CI |
| 3 | Reranker | MRR gain documented with before and after |
| 4 | tree-sitter chunking | comparison with line windows; ADR 0003 |
| 5 | Spec awareness (intent vs. implementation) | answers separate spec from code; new eval cases |
| 6 | Incremental indexing | partial reindex tested; time measured |
| 7 | Observability (`repoask stats`) | p50/p95, tokens and cost per model |
| 8 | Guardrails | prompt injection tests on indexed content |
| 9 | MCP server | Claude Code querying repoask; GIF demo in the README |
| 10 | Hosted demo + technical write-up | public link in the README; write-up with numbers |

**v1.0** ships when phases 1 to 9 are done and the section 5.3 targets are met or explained in the README.

## 10. Working conventions

- Code and README in English. Internal documents may be in Portuguese.
- No comments in code; clear names and small functions.
- `mypy --strict`, `ruff` and tests passing (`make check`) before every PR.
- Conventional Commits (`feat`, `fix`, `docs`, `test`, `refactor`, `perf`, `build`, `ci`, `chore`, `revert`). Scopes: `ingest`, `retrieval`, `generation`, `evals`, `api`, `cli`, `mcp`.
- One branch per feature (`feat/<topic>`), PR title in the convention, squash merge.
- Changes to chunking, retrieval or prompts require before and after `repoask eval` output in the PR.
- Tests run without network or keys: use `HashingEmbedder`, `ExtractiveLLM` or monkeypatch `post_json`.

## 11. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Metrics inflated by a small or biased dataset | unanswerable questions, datasets from different repositories, and publishing the dataset alongside the results |
| API cost during evals | Haiku by default, embedding cache, and an offline CI eval gate (hashing + extractive) |
| Scope creep | roadmap closed at 10 phases; anything else goes to "post-v1.0" |
