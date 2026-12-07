from __future__ import annotations

from typing import Any


def format_value(name: str, value: float) -> str:
    if isinstance(value, int):
        return str(value)
    if name.endswith("_usd"):
        return f"${value:.6f}"
    if name.endswith("_ms") or name.startswith("avg_"):
        return f"{value:.1f}"
    return f"{value:.3f}"


def config_line(config: dict[str, Any]) -> str:
    return " · ".join(f"{key}: `{value}`" for key, value in config.items())


def retrieval_table(retrieval: dict[str, dict[str, float]]) -> list[str]:
    metrics = list(next(iter(retrieval.values())))
    lines = ["| Retriever | " + " | ".join(metrics) + " |", "|---" * (len(metrics) + 1) + "|"]
    for mode, scores in retrieval.items():
        lines.append(f"| {mode} | " + " | ".join(format_value(m, scores[m]) for m in metrics) + " |")
    return lines


def answers_table(answers: dict[str, float]) -> list[str]:
    lines = ["| Metric | Value |", "|---|---|"]
    lines.extend(f"| {name} | {format_value(name, value)} |" for name, value in answers.items())
    return lines


def render_markdown(report: dict[str, Any]) -> str:
    sections: list[str] = []
    if report.get("config"):
        sections.append(config_line(report["config"]))
    if report.get("retrieval"):
        sections.append("\n".join(retrieval_table(report["retrieval"])))
    if report.get("answers"):
        sections.append("\n".join(answers_table(report["answers"])))
    return "\n\n".join(sections) + "\n"
