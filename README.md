# repoask

> Ask questions about any code repository and get answers grounded in `file:line` citations, using hybrid retrieval (BM25 + embeddings) and a measurable eval suite.

[![CI](https://github.com/gitirana/repoask/actions/workflows/ci.yml/badge.svg)](https://github.com/gitirana/repoask/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)
[![Conventional Commits](https://img.shields.io/badge/Conventional%20Commits-1.0.0-yellow.svg)](https://conventionalcommits.org)

Example against the fixture repository in `tests/fixtures/sample_repo`:

```text
$ repoask ask "How long does a session last without activity?"
Sessions expire after 30 minutes of inactivity [1], enforced by SESSION_TIMEOUT in Session.is_expired [2].

  - specs/001-auth/spec.md:1-12
  - src/auth/session.py:1-12
```

## Why

Teams that build with AI coding agents and spec-driven workflows (for example GitHub SpecKit) end up with intent spread across specs, READMEs and code. repoask indexes all of it and answers questions such as "what does the spec say about X, and does the code do that?", always pointing to the exact lines it used, and saying so when the answer is not in the repository.

## How it works

```mermaid
flowchart LR
    A[Repository] --> B[Ingest<br/>markdown by heading<br/>code by line windows]
    B --> C[(Chunks + line ranges)]
    C --> D[BM25 index]
    C --> E[Embeddings<br/>Voyage or local hashing]
    Q[Question] --> D & E
    D --> F[Reciprocal Rank Fusion]
    E --> F
    F --> G[Top-k blocks numbered 1..k]
    G --> H[Claude<br/>cite every claim or abstain]
    H --> I[Answer + file:line citations]
```

- **Chunking** keeps line ranges so every answer is verifiable. Markdown is split by heading (ignoring `#` inside code fences); code uses overlapping line windows.
- **Hybrid retrieval** fuses BM25, which is strong on identifiers such as `SESSION_TIMEOUT`, with dense embeddings, which are strong on paraphrased questions, through Reciprocal Rank Fusion.
- **Grounded generation**: the model sees numbered blocks, must cite them as `[n]`, and must abstain when the context does not answer. Citations are mapped back to `path:start-end`.
- **Providers behind small interfaces**: `Embedder` (Voyage `voyage-code-3` or an offline hashing embedder) and `LLM` (Claude or an extractive baseline), so tests and CI run with no API keys.

More detail in [docs/architecture.md](docs/architecture.md), the decision records in [docs/adr](docs/adr), and the goals, requirements and v1.0 targets in [docs/vision.md](docs/vision.md).

## Quick start

```bash
pip install -e ".[api,dev]"
export ANTHROPIC_API_KEY=...            # VOYAGE_API_KEY too if you use --embedder voyage

repoask index path/to/your/repo         # writes .repoask/
repoask ask "Where is the retry policy for HTTP calls defined?"
repoask serve                           # POST /ask on http://127.0.0.1:8000
```

With Docker:

```bash
docker build -t repoask .
docker run --rm -e ANTHROPIC_API_KEY -v "$PWD:/repo" repoask index /repo --out /repo/.repoask
```

## Evaluation

Every change runs the eval suite in CI. Datasets live in [`evals/`](evals) as JSONL: a question, the files that should be retrieved, keywords the answer must contain, and whether the question is answerable at all.

```bash
repoask eval evals/self.jsonl -k 5            # retrieval + answer quality
repoask eval evals/self.jsonl --judge claude  # adds LLM-as-judge faithfulness
```

Retrieval on this repository itself (`evals/self.jsonl`, 12 questions, offline hashing embedder, k=5):

| Retriever | hit@5 | recall@5 | MRR@5 |
| --- | --- | --- | --- |
| BM25 | 0.917 | 0.917 | 0.653 |
| Dense (hashing) | 0.833 | 0.833 | 0.681 |
| **Hybrid (RRF)** | **0.917** | **0.917** | **0.674** |

Answer-level metrics reported by `repoask eval`:

| Metric | Meaning |
| --- | --- |
| `cited` | share of answerable questions whose answer has at least one valid citation |
| `citation_precision` | share of citations pointing to an expected file |
| `keyword_recall` | share of required facts present in the answer |
| `correct_abstention` | share of unanswerable questions where the model refused to guess |
| `faithfulness` | 1–5 judge score, normalized, for claims supported by the cited context |
| `p50_latency_ms`, `avg_tokens` | cost and speed per question |

## Project layout

```text
src/repoask/
  ingest.py      repository walk and chunking with line ranges
  bm25.py        lexical retrieval
  embeddings.py  Embedder interface, Voyage and hashing implementations
  index.py       persisted index (chunks.jsonl + vectors.npy)
  retrieve.py    hybrid retrieval with Reciprocal Rank Fusion
  generate.py    prompt, Claude client, citation extraction
  pipeline.py    retrieve -> generate -> answer with usage
  evals.py       retrieval and answer metrics, LLM judge
  api.py         FastAPI app
  cli.py         index / ask / eval / serve
evals/           JSONL datasets
tests/           unit and end-to-end tests with a fixture repository
```

## Design decisions and trade-offs

- **NumPy brute-force search instead of a vector database.** A repository rarely exceeds tens of thousands of chunks, where exact search is fast and has no infrastructure. The `Index` class is the seam for swapping in pgvector later.
- **Standard-library HTTP client.** Fewer dependencies and explicit retries with backoff for 429/5xx.
- **Reciprocal Rank Fusion over weighted score sums.** BM25 and cosine scores live on different scales; rank fusion needs no calibration.
- **Offline defaults.** The hashing embedder and extractive LLM make tests deterministic and let CI gate on retrieval quality without secrets.

## Known limitations

- Code chunks are line windows, not syntax-aware; a function can be split across two chunks.
- The hashing embedder is a baseline; real semantic recall needs Voyage or another model.
- No reranker yet, and the index is rebuilt from scratch on every run.

## Roadmap

- [ ] Syntax-aware chunking with tree-sitter
- [ ] Cross-encoder reranking and its effect on MRR
- [ ] Incremental indexing by git diff
- [ ] Eval dataset over a real SpecKit project
- [ ] Hosted demo

The full phased roadmap and v1.0 target metrics are in [docs/vision.md](docs/vision.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Commits follow [Conventional Commits](https://www.conventionalcommits.org) and releases are generated from them.

## License

[MIT](LICENSE)
