from __future__ import annotations

from dataclasses import dataclass

from repoask.embeddings import Embedder
from repoask.index import Index
from repoask.models import Hit


def reciprocal_rank_fusion(
    rankings: dict[str, list[int]], k: int = 60, weights: dict[str, float] | None = None
) -> list[tuple[int, float, tuple[str, ...]]]:
    weights = weights or {}
    scores: dict[int, float] = {}
    sources: dict[int, list[str]] = {}
    for name, ranking in rankings.items():
        weight = weights.get(name, 1.0)
        for rank, doc in enumerate(ranking):
            scores[doc] = scores.get(doc, 0.0) + weight / (k + rank + 1)
            sources.setdefault(doc, []).append(name)
    ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
    return [(doc, score, tuple(sources[doc])) for doc, score in ordered]


@dataclass
class HybridRetriever:
    index: Index
    embedder: Embedder
    candidates: int = 30
    mode: str = "hybrid"

    def retrieve(self, query: str, k: int = 6) -> list[Hit]:
        rankings: dict[str, list[int]] = {}
        if self.mode in {"hybrid", "bm25"}:
            rankings["bm25"] = [i for i, _ in self.index.bm25.top_k(query, self.candidates)]
        if self.mode in {"hybrid", "dense"}:
            vector = self.embedder.embed_query(query)
            rankings["dense"] = [i for i, _ in self.index.dense_top_k(vector, self.candidates)]
        fused = reciprocal_rank_fusion(rankings)
        return [Hit(self.index.chunks[i], score, sources) for i, score, sources in fused[:k]]
