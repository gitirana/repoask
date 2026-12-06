from __future__ import annotations

import time
from dataclasses import dataclass

from repoask.generate import LLM, SYSTEM_PROMPT, build_prompt, extract_citations
from repoask.models import Answer, Usage
from repoask.retrieve import HybridRetriever


@dataclass
class RAGPipeline:
    retriever: HybridRetriever
    llm: LLM
    top_k: int = 6

    def ask(self, question: str, k: int | None = None) -> Answer:
        started = time.perf_counter()
        hits = self.retriever.retrieve(question, k or self.top_k)
        if not hits:
            return Answer(question, "I could not find this in the repository.", [], [])
        completion = self.llm.complete(SYSTEM_PROMPT, build_prompt(question, hits))
        usage = Usage(
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
        )
        return Answer(question, completion.text, extract_citations(completion.text, hits), hits, usage)
