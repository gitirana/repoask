from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict
from pathlib import Path

from repoask.generate import LLM, Completion


def completion_key(model: str, system: str, prompt: str, max_tokens: int) -> str:
    raw = json.dumps([model, system, prompt, max_tokens], ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def load_completions(path: Path) -> dict[str, Completion]:
    if not path.exists():
        return {}
    entries = (json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip())
    return {entry.pop("key"): Completion(**entry) for entry in entries}


class CachedLLM:
    def __init__(self, inner: LLM, path: Path) -> None:
        self.inner = inner
        self.name = inner.name
        self.path = path
        self.entries = load_completions(path)
        self.hits = 0

    def complete(self, system: str, prompt: str, max_tokens: int = 800) -> Completion:
        key = completion_key(self.name, system, prompt, max_tokens)
        if key in self.entries:
            self.hits += 1
            return self.entries[key]
        started = time.perf_counter()
        completion = self.inner.complete(system, prompt, max_tokens)
        completion.elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
        self.entries[key] = completion
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"key": key, **asdict(completion)}, ensure_ascii=False) + "\n")
        return completion
