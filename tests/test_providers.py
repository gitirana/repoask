import io
import json
import urllib.error

import numpy as np
import pytest

from repoask import embeddings, generate, http
from repoask.embeddings import HashingEmbedder, VoyageEmbedder, build_embedder
from repoask.evals import judge_faithfulness
from repoask.generate import ClaudeLLM, Completion, build_llm
from repoask.models import Answer, Chunk, Hit


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_post_json_retries_on_rate_limit(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request)
        if len(calls) == 1:
            raise urllib.error.HTTPError(request.full_url, 429, "busy", {}, io.BytesIO(b"slow down"))
        return FakeResponse(json.dumps({"ok": True}).encode())

    monkeypatch.setattr(http.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(http.time, "sleep", lambda _: None)
    assert http.post_json("https://x", {}, {}) == {"ok": True}
    assert len(calls) == 2


def test_post_json_raises_on_client_error(monkeypatch):
    def fake_urlopen(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 400, "bad", {}, io.BytesIO(b"invalid"))

    monkeypatch.setattr(http.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(http.HTTPError) as error:
        http.post_json("https://x", {}, {})
    assert error.value.status == 400


def test_voyage_embedder_batches_and_normalizes(monkeypatch):
    batches = []

    def fake_post(url, payload, headers):
        batches.append(payload["input"])
        data = [{"index": i, "embedding": [3.0, 4.0]} for i in range(len(payload["input"]))]
        return {"data": list(reversed(data))}

    monkeypatch.setattr(embeddings, "post_json", fake_post)
    embedder = VoyageEmbedder(api_key="k", batch_size=2)
    matrix = embedder.embed_documents(["a", "b", "c"])
    assert batches == [["a", "b"], ["c"]]
    assert np.allclose(matrix[0], [0.6, 0.8])
    assert embedder.embed_query("q").shape == (2,)


def test_claude_llm_reads_text_and_usage(monkeypatch):
    def fake_post(url, payload, headers):
        assert headers["anthropic-version"] == "2023-06-01"
        return {
            "content": [{"type": "text", "text": "Answer [1]"}],
            "usage": {"input_tokens": 120, "output_tokens": 8},
        }

    monkeypatch.setattr(generate, "post_json", fake_post)
    completion = ClaudeLLM(model="claude-test", api_key="k").complete("sys", "prompt")
    assert completion == Completion("Answer [1]", 120, 8)


def test_factories(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.setenv("VOYAGE_API_KEY", "k")
    assert isinstance(build_embedder("hashing"), HashingEmbedder)
    assert build_embedder("voyage:voyage-3").model == "voyage-3"
    assert build_llm("extractive").name == "extractive"
    assert build_llm("claude").name
    with pytest.raises(ValueError):
        build_embedder("unknown")


def test_judge_faithfulness_parses_score():
    class Judge:
        name = "judge"

        def complete(self, system, prompt, max_tokens=800):
            return Completion("4")

    chunk = Chunk("1", "a.py", 1, 2, "x = 1", "code")
    answer = Answer("q", "x is 1 [1]", ["a.py:1-2"], [Hit(chunk, 1.0)])
    assert judge_faithfulness(Judge(), answer) == 0.8
