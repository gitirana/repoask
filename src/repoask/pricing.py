from __future__ import annotations

MILLION = 1_000_000

LLM_PRICES_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}

EMBEDDING_PRICES_PER_MTOK: dict[str, float] = {
    "voyage-code-3": 0.18,
}


def llm_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    input_price, output_price = LLM_PRICES_PER_MTOK.get(model, (0.0, 0.0))
    return (input_tokens * input_price + output_tokens * output_price) / MILLION


def embedding_cost(model: str, tokens: int) -> float:
    return tokens * EMBEDDING_PRICES_PER_MTOK.get(model, 0.0) / MILLION
