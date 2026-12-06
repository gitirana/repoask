from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from repoask.bm25 import BM25
from repoask.embeddings import Embedder
from repoask.models import Chunk


def searchable_text(chunk: Chunk) -> str:
    header = f"{chunk.path} {chunk.heading}".strip()
    return f"{header}\n{chunk.text}"


@dataclass
class Index:
    chunks: list[Chunk]
    vectors: np.ndarray
    embedder_name: str

    def __post_init__(self) -> None:
        self.bm25 = BM25([searchable_text(c) for c in self.chunks])

    @classmethod
    def build(cls, chunks: list[Chunk], embedder: Embedder) -> Index:
        vectors = embedder.embed_documents([searchable_text(c) for c in chunks])
        return cls(chunks=chunks, vectors=vectors, embedder_name=embedder.name)

    def dense_top_k(self, query_vector: np.ndarray, k: int) -> list[tuple[int, float]]:
        if not len(self.chunks):
            return []
        scores = self.vectors @ query_vector
        order = np.argsort(-scores)[:k]
        return [(int(i), float(scores[i])) for i in order]

    def save(self, directory: Path) -> None:
        directory.mkdir(parents=True, exist_ok=True)
        np.save(directory / "vectors.npy", self.vectors)
        with (directory / "chunks.jsonl").open("w", encoding="utf-8") as handle:
            for chunk in self.chunks:
                handle.write(json.dumps(chunk.to_dict(), ensure_ascii=False) + "\n")
        (directory / "meta.json").write_text(
            json.dumps({"embedder": self.embedder_name, "chunks": len(self.chunks)}, indent=2)
        )

    @classmethod
    def load(cls, directory: Path) -> Index:
        meta = json.loads((directory / "meta.json").read_text())
        with (directory / "chunks.jsonl").open(encoding="utf-8") as handle:
            chunks = [Chunk.from_dict(json.loads(line)) for line in handle if line.strip()]
        vectors = np.load(directory / "vectors.npy")
        return cls(chunks=chunks, vectors=vectors, embedder_name=meta["embedder"])
