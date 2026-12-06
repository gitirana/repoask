# Architecture

## Flow

```mermaid
sequenceDiagram
    participant U as User
    participant P as RAGPipeline
    participant R as HybridRetriever
    participant I as Index
    participant L as LLM
    U->>P: ask(question)
    P->>R: retrieve(question, k)
    R->>I: BM25 top-N
    R->>I: dense top-N (query embedding)
    R-->>P: fused top-k hits (RRF)
    P->>L: system prompt + numbered blocks
    L-->>P: answer with [n] markers
    P-->>U: answer, file:line citations, usage
```

## Modules and seams

| Module | Responsibility | Seam |
| --- | --- | --- |
| `ingest` | walk the repo, skip build and vendor folders, chunk with line ranges | `ChunkingConfig` |
| `bm25` | lexical scoring with identifier-aware tokenization | |
| `embeddings` | `Embedder` protocol | Voyage, hashing |
| `index` | chunks and vectors persisted as `chunks.jsonl` + `vectors.npy` | swap for pgvector |
| `retrieve` | Reciprocal Rank Fusion of BM25 and dense rankings | `mode`: bm25, dense, hybrid |
| `generate` | prompt, `LLM` protocol, citation parsing | Claude, extractive |
| `evals` | retrieval and answer metrics, LLM judge | JSONL datasets |

## Chunk identity

A chunk id is a hash of `path:start:end`, so the same span keeps its id across rebuilds. This is the basis for incremental indexing.
