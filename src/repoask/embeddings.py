from __future__ import annotations

import hashlib
import os
import time
from itertools import pairwise
from typing import Any, Protocol

import numpy as np

from repoask.http import post_json
from repoask.text import tokenize


class Embedder(Protocol):
    name: str
    model: str
    dimensions: int
    tokens_used: int

    def embed_documents(self, texts: list[str]) -> np.ndarray: ...

    def embed_query(self, text: str) -> np.ndarray: ...


def normalize(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=-1, keepdims=True)
    norms[norms == 0] = 1.0
    result: np.ndarray = matrix / norms
    return result


class HashingEmbedder:
    def __init__(self, dimensions: int = 1024) -> None:
        self.dimensions = dimensions
        self.name = f"hashing-{dimensions}"
        self.model = self.name
        self.tokens_used = 0

    def _bucket(self, feature: str) -> tuple[int, float]:
        digest = hashlib.blake2b(feature.encode(), digest_size=8).digest()
        value = int.from_bytes(digest, "little")
        return value % self.dimensions, 1.0 if (value >> 63) & 1 else -1.0

    def _vector(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dimensions, dtype=np.float32)
        tokens = tokenize(text)
        features = tokens + [f"{a}|{b}" for a, b in pairwise(tokens)]
        for feature in features:
            index, sign = self._bucket(feature)
            vector[index] += sign
        return vector

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dimensions), dtype=np.float32)
        return normalize(np.stack([self._vector(t) for t in texts]))

    def embed_query(self, text: str) -> np.ndarray:
        vector: np.ndarray = normalize(self._vector(text)[None, :])[0]
        return vector


class VoyageEmbedder:
    url = "https://api.voyageai.com/v1/embeddings"

    def __init__(
        self,
        model: str = "voyage-code-3",
        api_key: str | None = None,
        batch_size: int | None = None,
        pause: float | None = None,
    ):
        self.model = model
        self.name = f"voyage-{model}"
        self.api_key = api_key or os.environ["VOYAGE_API_KEY"]
        self.batch_size = batch_size or int(os.environ.get("REPOASK_VOYAGE_BATCH", "64"))
        self.pause = pause if pause is not None else float(os.environ.get("REPOASK_VOYAGE_PAUSE", "0"))
        self.dimensions = 1024
        self.tokens_used = 0
        self.requests = 0
        self.query_cache: dict[str, np.ndarray] = {}

    def _post(self, batch: list[str], input_type: str) -> dict[str, Any]:
        if self.requests and self.pause:
            time.sleep(self.pause)
        self.requests += 1
        return post_json(
            self.url,
            {"input": batch, "model": self.model, "input_type": input_type},
            {"authorization": f"Bearer {self.api_key}"},
        )

    def _embed(self, texts: list[str], input_type: str) -> np.ndarray:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), self.batch_size):
            batch = texts[start : start + self.batch_size]
            response = self._post(batch, input_type)
            vectors.extend(item["embedding"] for item in sorted(response["data"], key=lambda d: d["index"]))
            self.tokens_used += int(response.get("usage", {}).get("total_tokens", 0))
        matrix = np.asarray(vectors, dtype=np.float32)
        self.dimensions = matrix.shape[1] if matrix.size else self.dimensions
        return normalize(matrix)

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self._embed(texts, "document")

    def embed_query(self, text: str) -> np.ndarray:
        if text not in self.query_cache:
            self.query_cache[text] = self._embed([text], "query")[0]
        return self.query_cache[text]


def build_embedder(name: str) -> Embedder:
    if name == "hashing":
        return HashingEmbedder()
    if name.startswith("voyage"):
        model = name.split(":", 1)[1] if ":" in name else "voyage-code-3"
        return VoyageEmbedder(model=model)
    raise ValueError(f"unknown embedder: {name}")
