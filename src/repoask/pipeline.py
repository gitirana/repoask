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
        retrieved = time.perf_counter()
        completion = self.llm.complete(SYSTEM_PROMPT, build_prompt(question, hits))
        generation_ms = completion.elapsed_ms
        if generation_ms is None:
            generation_ms = (time.perf_counter() - retrieved) * 1000
        usage = Usage(
            input_tokens=completion.input_tokens,
            output_tokens=completion.output_tokens,
            latency_ms=round((retrieved - started) * 1000 + generation_ms, 1),
        )
        return Answer(question, completion.text, extract_citations(completion.text, hits), hits, usage)
