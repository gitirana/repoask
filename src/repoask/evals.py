from __future__ import annotations

import json
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoask.generate import LLM, MeteredLLM
from repoask.http import HTTPError
from repoask.models import Answer, Hit
from repoask.pipeline import RAGPipeline
from repoask.pricing import embedding_cost, llm_cost
from repoask.retrieve import HybridRetriever

ABSTAIN = "could not find this in the repository"

JUDGE_PROMPT = """You grade whether an answer is supported by the context it cites.
Context:
{context}

Question: {question}
Answer: {answer}

Reply with only a single integer from 1 to 5, where 5 means every claim is supported by the context and 1 means it is mostly unsupported."""


@dataclass
class EvalCase:
    question: str
    expected_paths: list[str] = field(default_factory=list)
    must_include: list[str] = field(default_factory=list)
    answerable: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> EvalCase:
        return cls(
            question=data["question"],
            expected_paths=data.get("expected_paths", []),
            must_include=data.get("must_include", []),
            answerable=data.get("answerable", True),
        )


def load_dataset(path: Path) -> list[EvalCase]:
    with path.open(encoding="utf-8") as handle:
        return [EvalCase.from_dict(json.loads(line)) for line in handle if line.strip()]


def path_of(citation: str) -> str:
    return citation.rsplit(":", 1)[0]


def matches(path: str, expected: list[str]) -> bool:
    return any(path == e or path.startswith(e.rstrip("/") + "/") for e in expected)


def retrieval_metrics(hits: list[Hit], expected: list[str]) -> dict[str, float]:
    paths = [h.chunk.path for h in hits]
    first = next((rank for rank, p in enumerate(paths, start=1) if matches(p, expected)), None)
    found = {e for e in expected if any(matches(p, [e]) for p in paths)}
    return {
        "hit": 1.0 if first else 0.0,
        "recall": len(found) / len(expected) if expected else 0.0,
        "mrr": 1.0 / first if first else 0.0,
    }


def answer_metrics(answer: Answer, case: EvalCase) -> dict[str, float]:
    abstained = ABSTAIN in answer.text.lower()
    if not case.answerable:
        return {"abstention": 1.0 if abstained else 0.0}
    cited = [path_of(c) for c in answer.citations]
    precision = sum(matches(p, case.expected_paths) for p in cited) / len(cited) if cited else 0.0
    lowered = answer.text.lower()
    keywords = (
        sum(k.lower() in lowered for k in case.must_include) / len(case.must_include)
        if case.must_include
        else 1.0
    )
    return {
        "cited": 1.0 if cited else 0.0,
        "citation_precision": precision,
        "keyword_recall": keywords,
        "false_abstention": 1.0 if abstained else 0.0,
    }


def judge_faithfulness(judge: LLM, answer: Answer) -> float | None:
    if not answer.hits or ABSTAIN in answer.text.lower():
        return None
    context = "\n\n".join(f"[{i}] {h.chunk.text[:1500]}" for i, h in enumerate(answer.hits, start=1))
    completion = judge.complete(
        "You are a strict evaluator.",
        JUDGE_PROMPT.format(context=context, question=answer.question, answer=answer.text),
        max_tokens=2048,
    )
    match = re.search(r"[1-5]", completion.text)
    return int(match.group()) / 5 if match else None


def mean(values: list[float]) -> float:
    return round(statistics.fmean(values), 3) if values else 0.0


def evaluate_retrieval(retriever: HybridRetriever, cases: list[EvalCase], k: int) -> dict[str, float]:
    rows = [
        retrieval_metrics(retriever.retrieve(c.question, k), c.expected_paths) for c in cases if c.answerable
    ]
    return {f"{name}@{k}": mean([r[name] for r in rows]) for name in ("hit", "recall", "mrr")}


def latency_percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    ordered = sorted(values)
    position = fraction * (len(ordered) - 1)
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    return round(ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower), 2)


@dataclass
class RunLog:
    answered: list[dict[str, float]] = field(default_factory=list)
    abstentions: list[float] = field(default_factory=list)
    faithfulness: list[float] = field(default_factory=list)
    latencies: list[float] = field(default_factory=list)
    input_tokens: list[int] = field(default_factory=list)
    output_tokens: list[int] = field(default_factory=list)
    judge_errors: int = 0


def safe_judge(judge: LLM, answer: Answer, log: RunLog) -> float | None:
    try:
        return judge_faithfulness(judge, answer)
    except HTTPError:
        log.judge_errors += 1
        return None


def run_cases(pipeline: RAGPipeline, cases: list[EvalCase], judge: LLM | None) -> RunLog:
    log = RunLog()
    for case in cases:
        answer = pipeline.ask(case.question)
        log.latencies.append(answer.usage.latency_ms)
        log.input_tokens.append(answer.usage.input_tokens)
        log.output_tokens.append(answer.usage.output_tokens)
        scores = answer_metrics(answer, case)
        if not case.answerable:
            log.abstentions.append(scores["abstention"])
            continue
        log.answered.append(scores)
        score = safe_judge(judge, answer, log) if judge else None
        if score is not None:
            log.faithfulness.append(score)
    return log


def operations(log: RunLog, model: str, query_cost: float, judge_cost: float) -> dict[str, float]:
    questions = len(log.latencies) or 1
    generation_cost = llm_cost(model, sum(log.input_tokens), sum(log.output_tokens))
    return {
        "p50_latency_ms": round(statistics.median(log.latencies), 1) if log.latencies else 0.0,
        "p95_latency_ms": latency_percentile(log.latencies, 0.95),
        "avg_input_tokens": round(sum(log.input_tokens) / questions, 1),
        "avg_output_tokens": round(sum(log.output_tokens) / questions, 1),
        "avg_tokens": round((sum(log.input_tokens) + sum(log.output_tokens)) / questions, 1),
        "cost_per_question_usd": round((generation_cost + query_cost) / questions, 6),
        "judge_cost_usd": round(judge_cost, 6),
        "total_cost_usd": round(generation_cost + query_cost + judge_cost, 6),
    }


def evaluate_pipeline(
    pipeline: RAGPipeline, cases: list[EvalCase], judge: LLM | None = None
) -> dict[str, Any]:
    embedder = pipeline.retriever.embedder
    tokens_before = embedder.tokens_used
    metered = MeteredLLM(judge) if judge else None
    log = run_cases(pipeline, cases, metered)
    query_cost = embedding_cost(embedder.model, embedder.tokens_used - tokens_before)
    summary: dict[str, float] = {
        name: mean([row[name] for row in log.answered])
        for name in ("cited", "citation_precision", "keyword_recall", "false_abstention")
    }
    summary["correct_abstention"] = mean(log.abstentions)
    if judge:
        summary["faithfulness"] = mean(log.faithfulness)
        summary["judged"] = len(log.faithfulness)
        summary["judge_errors"] = log.judge_errors
    summary.update(operations(log, pipeline.llm.name, query_cost, metered.cost if metered else 0.0))
    return summary
