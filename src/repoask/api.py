from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from pydantic import BaseModel, Field

from repoask.pipeline import RAGPipeline


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    k: int | None = Field(default=None, ge=1, le=20)


def create_app(pipeline: RAGPipeline) -> FastAPI:
    app = FastAPI(title="repoask", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {"status": "ok", "chunks": len(pipeline.retriever.index.chunks)}

    @app.post("/ask")
    def ask(request: AskRequest) -> dict[str, Any]:
        return pipeline.ask(request.question, request.k).to_dict()

    return app
