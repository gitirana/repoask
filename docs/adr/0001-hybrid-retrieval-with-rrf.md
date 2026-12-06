# 1. Hybrid retrieval with Reciprocal Rank Fusion

Date: 2026-12-06

## Status

Accepted

## Context

Questions about code mix exact identifiers (`SESSION_TIMEOUT`, `invoice_total`) with natural language ("how long until a session expires"). Lexical search handles the first, embeddings the second. Their raw scores are on different scales.

## Decision

Retrieve the top N candidates from BM25 and from dense search independently and fuse them with Reciprocal Rank Fusion (k = 60). Expose `mode` so each retriever can be evaluated alone.

## Consequences

No score calibration is needed, and the eval suite reports all three modes side by side. Fusion can promote a chunk that only one retriever found, which a reranker may later correct.
