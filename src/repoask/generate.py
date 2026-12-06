from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Protocol

from repoask.http import post_json
from repoask.models import Hit

SYSTEM_PROMPT = """You answer questions about a software repository using only the numbered context blocks provided.
Rules:
- Every factual sentence must end with one or more citations like [1] or [2][4] pointing to the blocks that support it.
- If the context does not contain the answer, reply exactly: "I could not find this in the repository."
- Be concise. Prefer the specs and READMEs for intent, and the code for actual behaviour; say so when they disagree."""

CITATION = re.compile(r"\[(\d+)\]")


@dataclass
class Completion:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


class LLM(Protocol):
    name: str

    def complete(self, system: str, prompt: str, max_tokens: int = 800) -> Completion: ...


class ClaudeLLM:
    url = "https://api.anthropic.com/v1/messages"

    def __init__(self, model: str | None = None, api_key: str | None = None) -> None:
        self.model = model or os.environ.get("REPOASK_MODEL", "claude-haiku-5-5")
        self.name = self.model
        self.api_key = api_key or os.environ["ANTHROPIC_API_KEY"]

    def complete(self, system: str, prompt: str, max_tokens: int = 800) -> Completion:
        response = post_json(
            self.url,
            {
                "model": self.model,
                "max_tokens": max_tokens,
                "system": system,
                "messages": [{"role": "user", "content": prompt}],
            },
            {"x-api-key": self.api_key, "anthropic-version": "2023-06-01"},
        )
        text = "".join(block.get("text", "") for block in response["content"] if block["type"] == "text")
        usage = response.get("usage", {})
        return Completion(text, usage.get("input_tokens", 0), usage.get("output_tokens", 0))


class ExtractiveLLM:
    name = "extractive"

    def complete(self, system: str, prompt: str, max_tokens: int = 800) -> Completion:
        match = re.search(r"\[1\] [^\n]+\n(.+?)(?:\n\n\[2\]|\n\nQuestion:)", prompt, re.S)
        if not match:
            return Completion("I could not find this in the repository.")
        first_line = next((line.strip() for line in match.group(1).splitlines() if line.strip()), "")
        return Completion(f"{first_line} [1]")


def build_prompt(question: str, hits: list[Hit], max_chars_per_block: int = 2400) -> str:
    blocks = []
    for number, hit in enumerate(hits, start=1):
        body = hit.chunk.text[:max_chars_per_block]
        blocks.append(f"[{number}] {hit.chunk.citation}\n{body}")
    context = "\n\n".join(blocks)
    return f"{context}\n\nQuestion: {question}\nAnswer with citations:"


def extract_citations(text: str, hits: list[Hit]) -> list[str]:
    seen: list[str] = []
    for raw in CITATION.findall(text):
        position = int(raw) - 1
        if 0 <= position < len(hits):
            citation = hits[position].chunk.citation
            if citation not in seen:
                seen.append(citation)
    return seen


def build_llm(name: str) -> LLM:
    if name == "extractive":
        return ExtractiveLLM()
    return ClaudeLLM(model=None if name == "claude" else name)
