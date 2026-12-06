from pathlib import Path

import pytest

from repoask.embeddings import HashingEmbedder
from repoask.generate import ExtractiveLLM
from repoask.index import Index
from repoask.ingest import load_repository
from repoask.pipeline import RAGPipeline
from repoask.retrieve import HybridRetriever

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def sample_repo() -> Path:
    return FIXTURES / "sample_repo"


@pytest.fixture(scope="session")
def embedder() -> HashingEmbedder:
    return HashingEmbedder(dimensions=512)


@pytest.fixture(scope="session")
def index(sample_repo: Path, embedder: HashingEmbedder) -> Index:
    return Index.build(load_repository(sample_repo), embedder)


@pytest.fixture()
def pipeline(index: Index, embedder: HashingEmbedder) -> RAGPipeline:
    return RAGPipeline(HybridRetriever(index, embedder), ExtractiveLLM(), top_k=4)
