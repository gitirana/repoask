from __future__ import annotations

import re

TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*|\d+")
CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
ENGLISH_STOPWORDS = frozenset(
    [
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "do",
        "does",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
    ]
)
PORTUGUESE_STOPWORDS = frozenset(
    [
        "o",
        "a",
        "os",
        "as",
        "de",
        "da",
        "do",
        "das",
        "dos",
        "e",
        "em",
        "no",
        "na",
        "nos",
        "nas",
        "um",
        "uma",
        "que",
        "como",
        "para",
        "por",
        "com",
        "se",
    ]
)
STOPWORDS = ENGLISH_STOPWORDS | PORTUGUESE_STOPWORDS


def tokenize(text: str) -> list[str]:
    tokens: list[str] = []
    for raw in TOKEN.findall(text):
        parts = [raw] + [p for piece in raw.split("_") for p in CAMEL.split(piece) if p]
        for part in dict.fromkeys(parts):
            lowered = part.lower()
            if len(lowered) > 1 and lowered not in STOPWORDS:
                tokens.append(lowered)
    return tokens
