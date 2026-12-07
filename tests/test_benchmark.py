import io
import json
import urllib.error

import numpy as np
import pytest

from repoask import embeddings, generate, http
from repoask.cache import CachedLLM
from repoask.cli import main
from repoask.embeddings import VoyageEmbedder
from repoask.evals import EvalCase, evaluate_pipeline, latency_percentile
from repoask.generate import ClaudeLLM, Completion, GeminiLLM, GroqLLM, MeteredLLM, build_llm
from repoask.pricing import embedding_cost, llm_cost
from repoask.report import render_markdown


def test_llm_cost_uses_price_per_million_tokens():
    assert llm_cost("claude-haiku-5-5", 1_000_000, 1_000_000) == pytest.approx(0.60)
    assert llm_cost("claude-sonnet-5-5", 500_000, 100_000) == pytest.approx(2.0)


def test_unknown_models_cost_nothing():
    assert llm_cost("extractive", 100, 100) == 0.0
    assert embedding_cost("hashing-1024", 100) == 0.0


def test_embedding_cost():
    assert embedding_cost("voyage-code-3", 2_000_000) == pytest.approx(0.36)


def test_voyage_embedder_counts_tokens(monkeypatch):
    def fake_post(url, payload, headers):
        data = [{"index": i, "embedding": [1.0, 0.0]} for i in range(len(payload["input"]))]
        return {"data": data, "usage": {"total_tokens": 7 * len(payload["input"])}}

    monkeypatch.setattr(embeddings, "post_json", fake_post)
    embedder = VoyageEmbedder(api_key="k", batch_size=2)
    embedder.embed_documents(["a", "b", "c"])
    embedder.embed_query("q")
    assert embedder.tokens_used == 28


def test_claude_llm_sends_effort(monkeypatch):
    sent = {}

    def fake_post(url, payload, headers):
        sent.update(payload)
        return {"content": [{"type": "thinking", "thinking": ""}, {"type": "text", "text": "4"}], "usage": {}}

    monkeypatch.setattr(generate, "post_json", fake_post)
    completion = ClaudeLLM(model="claude-test", api_key="k", effort="low").complete("s", "p")
    assert sent["output_config"] == {"effort": "low"}
    assert completion.text == "4"


def test_claude_llm_reads_effort_from_environment(monkeypatch):
    monkeypatch.setenv("REPOASK_EFFORT", "medium")
    assert ClaudeLLM(model="m", api_key="k").effort == "medium"


def test_metered_llm_sums_usage():
    class Fixed:
        name = "claude-haiku-5-5"

        def complete(self, system, prompt, max_tokens=800):
            return Completion("3", 1000, 10)

    metered = MeteredLLM(Fixed())
    metered.complete("s", "p")
    metered.complete("s", "p")
    assert metered.name == "claude-haiku-5-5"
    assert (metered.input_tokens, metered.output_tokens) == (2000, 20)
    assert metered.cost == pytest.approx(llm_cost("claude-haiku-5-5", 2000, 20))


def test_latency_percentile():
    assert latency_percentile([], 0.95) == 0.0
    assert latency_percentile([5.0], 0.95) == 5.0
    assert latency_percentile([float(v) for v in range(1, 101)], 0.95) == pytest.approx(95.05)


def test_pipeline_eval_reports_operations(pipeline):
    cases = [
        EvalCase("What is the invoice tax rate?", ["src/billing"]),
        EvalCase("Who won the 1994 World Cup?", answerable=False),
    ]
    summary = evaluate_pipeline(pipeline, cases)
    for key in ("p50_latency_ms", "p95_latency_ms", "avg_input_tokens", "avg_output_tokens"):
        assert key in summary
    assert summary["cost_per_question_usd"] == 0.0
    assert summary["total_cost_usd"] == 0.0


def test_pipeline_eval_reports_judge_cost(pipeline):
    class Judge:
        name = "claude-sonnet-5-5"

        def complete(self, system, prompt, max_tokens=800):
            return Completion("5", 1_000_000, 0)

    summary = evaluate_pipeline(
        pipeline, [EvalCase("What is the invoice tax rate?", ["src/billing"])], Judge()
    )
    assert summary["faithfulness"] == 1.0
    assert summary["judge_cost_usd"] == pytest.approx(2.0)


def test_render_markdown_has_both_tables():
    report = {
        "config": {
            "dataset": "evals/self.jsonl",
            "embedder": "voyage-code-3",
            "llm": "m",
            "judge": "j",
            "k": 5,
        },
        "retrieval": {"bm25": {"hit@5": 0.5, "recall@5": 0.5, "mrr@5": 0.25}},
        "answers": {
            "cited": 1.0,
            "p50_latency_ms": 812.4,
            "cost_per_question_usd": 0.000321,
            "judge_errors": 2,
        },
    }
    markdown = render_markdown(report)
    assert "| bm25 | 0.500 | 0.500 | 0.250 |" in markdown
    assert "| cited | 1.000 |" in markdown
    assert "| p50_latency_ms | 812.4 |" in markdown
    assert "| cost_per_question_usd | $0.000321 |" in markdown
    assert "| judge_errors | 2 |" in markdown
    assert "voyage-code-3" in markdown


def test_cli_eval_writes_markdown(tmp_path, sample_repo, capsys):
    dataset = tmp_path / "cases.jsonl"
    dataset.write_text(
        json.dumps({"question": "What is the invoice tax rate?", "expected_paths": ["src/billing"]})
    )
    index = tmp_path / "index"
    assert main(["index", str(sample_repo), "--out", str(index)]) == 0
    markdown = tmp_path / "report.md"
    code = main(
        [
            "eval",
            str(dataset),
            "--index",
            str(index),
            "--llm",
            "extractive",
            "-k",
            "3",
            "--markdown",
            str(markdown),
        ]
    )
    assert code == 0
    report = json.loads(capsys.readouterr().out.split("\n", 1)[1])
    assert report["config"]["llm"] == "extractive"
    assert "| hybrid |" in markdown.read_text()
    assert np.isfinite(report["answers"]["p95_latency_ms"])


def test_voyage_embedder_caches_queries_and_pauses_between_requests(monkeypatch):
    calls = []
    pauses = []

    def fake_post(url, payload, headers):
        calls.append(payload["input"])
        return {"data": [{"index": i, "embedding": [1.0, 0.0]} for i in range(len(payload["input"]))]}

    monkeypatch.setattr(embeddings, "post_json", fake_post)
    monkeypatch.setattr(embeddings.time, "sleep", pauses.append)
    embedder = VoyageEmbedder(api_key="k", batch_size=1, pause=21.0)
    embedder.embed_documents(["a", "b"])
    embedder.embed_query("q")
    embedder.embed_query("q")
    assert calls == [["a"], ["b"], ["q"]]
    assert pauses == [21.0, 21.0]


def test_voyage_embedder_reads_limits_from_environment(monkeypatch):
    monkeypatch.setenv("REPOASK_VOYAGE_BATCH", "8")
    monkeypatch.setenv("REPOASK_VOYAGE_PAUSE", "20")
    embedder = VoyageEmbedder(api_key="k")
    assert (embedder.batch_size, embedder.pause) == (8, 20.0)


def test_groq_llm_reads_openai_compatible_response(monkeypatch):
    sent = {}

    def fake_post(url, payload, headers, retries):
        sent.update(payload, url=url, auth=headers["authorization"], retries=retries)
        return {
            "choices": [{"message": {"role": "assistant", "content": "Answer [1]"}}],
            "usage": {"prompt_tokens": 900, "completion_tokens": 12},
        }

    monkeypatch.setattr(generate, "post_json", fake_post)
    completion = GroqLLM("llama-3.3-70b-versatile", api_key="k").complete("sys", "prompt", max_tokens=50)
    assert completion == Completion("Answer [1]", 900, 12)
    assert sent["url"].endswith("/openai/v1/chat/completions")
    assert sent["auth"] == "Bearer k"
    assert sent["max_completion_tokens"] == 50
    assert sent["messages"][0] == {"role": "system", "content": "sys"}


def test_build_llm_creates_groq_models(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "k")
    llm = build_llm("groq:openai/gpt-oss-120b")
    assert isinstance(llm, GroqLLM)
    assert llm.model == "openai/gpt-oss-120b"
    assert llm.name == "groq:openai/gpt-oss-120b"


def test_post_json_honours_retry_after(monkeypatch):
    calls = []
    waits = []

    def fake_urlopen(request, timeout):
        calls.append(request)
        if len(calls) == 1:
            raise urllib.error.HTTPError(
                request.full_url, 429, "busy", {"retry-after": "37"}, io.BytesIO(b"")
            )
        return io.BytesIO(json.dumps({"ok": True}).encode())

    class Context(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def wrapped(request, timeout):
        result = fake_urlopen(request, timeout)
        return Context(result.getvalue())

    monkeypatch.setattr(http.urllib.request, "urlopen", wrapped)
    monkeypatch.setattr(http.time, "sleep", waits.append)
    assert http.post_json("https://x", {}, {}) == {"ok": True}
    assert waits == [37.0]


def test_retry_after_parsing():
    assert http.retry_after(None) == 0.0
    assert http.retry_after("abc") == 0.0
    assert http.retry_after("500") == 90.0


def test_gemini_llm_skips_thoughts_and_counts_them_as_output(monkeypatch):
    sent = {}

    def fake_post(url, payload, headers, retries):
        sent.update(payload, url=url, key=headers["x-goog-api-key"])
        return {
            "candidates": [
                {"content": {"parts": [{"text": "plan", "thought": True}, {"text": "Answer [2]"}]}}
            ],
            "usageMetadata": {"promptTokenCount": 700, "candidatesTokenCount": 9, "thoughtsTokenCount": 30},
        }

    monkeypatch.setattr(generate, "post_json", fake_post)
    completion = GeminiLLM("gemini-2.5-flash", api_key="k").complete("sys", "prompt", max_tokens=64)
    assert completion == Completion("Answer [2]", 700, 39)
    assert sent["url"].endswith("/models/gemini-2.5-flash:generateContent")
    assert sent["key"] == "k"
    assert sent["systemInstruction"] == {"parts": [{"text": "sys"}]}
    assert sent["generationConfig"] == {"maxOutputTokens": 64}


def test_gemini_llm_handles_empty_candidates(monkeypatch):
    monkeypatch.setattr(generate, "post_json", lambda url, payload, headers, retries: {"candidates": []})
    assert GeminiLLM("m", api_key="k").complete("s", "p") == Completion("", 0, 0)


def test_build_llm_creates_gemini_models(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    assert build_llm("gemini:gemini-2.5-flash").name == "gemini:gemini-2.5-flash"


def test_judge_outage_is_counted_instead_of_aborting(pipeline):
    class Unavailable:
        name = "gemini:busy"

        def complete(self, system, prompt, max_tokens=800):
            raise http.HTTPError(503, "high demand")

    summary = evaluate_pipeline(
        pipeline, [EvalCase("What is the invoice tax rate?", ["src/billing"])], Unavailable()
    )
    assert summary["judge_errors"] == 1
    assert summary["judged"] == 0
    assert summary["cited"] == 1.0


def test_post_json_retries_on_read_timeout(monkeypatch):
    calls = []

    class Context(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout):
        calls.append(timeout)
        if len(calls) == 1:
            raise TimeoutError("The read operation timed out")
        return Context(json.dumps({"ok": True}).encode())

    monkeypatch.setattr(http.urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setattr(http.time, "sleep", lambda _: None)
    assert http.post_json("https://x", {}, {}) == {"ok": True}
    assert calls == [120.0, 120.0]


class Counting:
    name = "gemini:test"

    def __init__(self):
        self.calls = 0

    def complete(self, system, prompt, max_tokens=800):
        self.calls += 1
        return Completion(f"answer {self.calls} [1]", 10, 2)


def test_cached_llm_reuses_completions_across_instances(tmp_path):
    path = tmp_path / "cache" / "completions.jsonl"
    inner = Counting()
    first = CachedLLM(inner, path).complete("s", "p")
    again = CachedLLM(inner, path)
    second = again.complete("s", "p")
    other = again.complete("s", "other")
    assert inner.calls == 2
    assert second.text == first.text == "answer 1 [1]"
    assert second.elapsed_ms is not None
    assert other.text == "answer 2 [1]"
    assert again.hits == 1


def test_pipeline_latency_uses_cached_generation_time(pipeline, tmp_path):
    class Slow:
        name = "slow"

        def complete(self, system, prompt, max_tokens=800):
            return Completion("x [1]", 1, 1, elapsed_ms=1500.0)

    pipeline.llm = Slow()
    assert pipeline.ask("What is the invoice tax rate?").usage.latency_ms >= 1500.0


def test_daily_quota_is_not_retried(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request)
        body = b"Generate content requests per day limit exceeded on Free Tier."
        raise urllib.error.HTTPError(request.full_url, 429, "quota", {}, io.BytesIO(body))

    monkeypatch.setattr(http.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(http.HTTPError):
        http.post_json("https://x", {}, {})
    assert len(calls) == 1


def test_cli_eval_cache_flag(tmp_path, sample_repo, capsys):
    dataset = tmp_path / "cases.jsonl"
    dataset.write_text(
        json.dumps({"question": "What is the invoice tax rate?", "expected_paths": ["src/billing"]})
    )
    index = tmp_path / "index"
    main(["index", str(sample_repo), "--out", str(index)])
    cache = tmp_path / "completions.jsonl"
    args = ["eval", str(dataset), "--index", str(index), "--llm", "extractive", "--cache", str(cache)]
    assert main(args) == 0
    assert len(cache.read_text().splitlines()) == 1
    assert main(args) == 0
    assert len(cache.read_text().splitlines()) == 1
