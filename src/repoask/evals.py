from __future__ import annotations

import json
import re
import statistics
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from repoask.generate import LLM
from repoask.models import Answer, Hit
from repoask.pipeline import RAGPipeline
from repoask.retrieve import HybridRetriever

ABSTAIN = "could not find this in the repository"

JUDGE_PROMPT = """You grade whether an answer is supported by the context it cites.
Context:
{context}

Question: {question}
Answer: {answer}

Reply with a single integer from 1 to 5, where 5 means every claim is supported by the context and 1 means it is mostly unsupported."""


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
        max_tokens=5,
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


def evaluate_pipeline(
    pipeline: RAGPipeline, cases: list[EvalCase], judge: LLM | None = None
) -> dict[str, Any]:
    answered: list[dict[str, float]] = []
    abstentions: list[float] = []
    faithfulness: list[float] = []
    latencies: list[float] = []
    tokens: list[int] = []
    for case in cases:
        answer = pipeline.ask(case.question)
        latencies.append(answer.usage.latency_ms)
        tokens.append(answer.usage.input_tokens + answer.usage.output_tokens)
        scores = answer_metrics(answer, case)
        if case.answerable:
            answered.append(scores)
            if judge:
                score = judge_faithfulness(judge, answer)
                if score is not None:
                    faithfulness.append(score)
        else:
            abstentions.append(scores["abstention"])
    summary: dict[str, float] = {
        name: mean([row[name] for row in answered])
        for name in ("cited", "citation_precision", "keyword_recall", "false_abstention")
    }
    summary["correct_abstention"] = mean(abstentions)
    if judge:
        summary["faithfulness"] = mean(faithfulness)
    summary["p50_latency_ms"] = round(statistics.median(latencies), 1) if latencies else 0.0
    summary["avg_tokens"] = round(statistics.fmean(tokens), 1) if tokens else 0.0
    return summary
