# 2. Exact vector search without a vector database

Date: 2026-12-06

## Status

Accepted

## Context

A single repository produces thousands, rarely more than tens of thousands, of chunks.

## Decision

Keep vectors in a NumPy matrix and compute exact cosine similarity. Persist the index as `vectors.npy` and `chunks.jsonl`.

## Consequences

Zero infrastructure and deterministic results. Multi-repository or very large indexes will need an approximate index such as pgvector behind the same `Index` interface.
