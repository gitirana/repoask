import pytest

from repoask.bm25 import BM25
from repoask.retrieve import HybridRetriever, reciprocal_rank_fusion
from repoask.text import tokenize


def test_tokenize_splits_identifiers():
    assert tokenize("SESSION_TIMEOUT isExpired") == [
        "session_timeout",
        "session",
        "timeout",
        "isexpired",
        "expired",
    ]


def test_bm25_prefers_documents_with_rare_terms():
    bm25 = BM25(["the cat sat", "the dog barked", "argon2 password hashing"])
    assert bm25.top_k("argon2 hashing", 1)[0][0] == 2


def test_rrf_rewards_agreement_between_retrievers():
    fused = reciprocal_rank_fusion({"bm25": [1, 2, 3], "dense": [2, 1, 4]})
    assert {fused[0][0], fused[1][0]} == {1, 2}
    assert fused[0][2] == ("bm25", "dense")
    assert fused[-1][0] in {3, 4}


@pytest.mark.parametrize("mode", ["bm25", "dense", "hybrid"])
def test_retriever_finds_session_timeout(index, embedder, mode):
    hits = HybridRetriever(index, embedder, mode=mode).retrieve("when does a session expire?", k=3)
    paths = [h.chunk.path for h in hits]
    assert any(p in {"src/auth/session.py", "specs/001-auth/spec.md"} for p in paths)


def test_index_roundtrip(tmp_path, index):
    index.save(tmp_path)
    loaded = type(index).load(tmp_path)
    assert loaded.chunks == index.chunks
    assert loaded.vectors.shape == index.vectors.shape
