from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from repoask.cache import CachedLLM
from repoask.embeddings import build_embedder
from repoask.evals import evaluate_pipeline, evaluate_retrieval, load_dataset
from repoask.generate import LLM, build_llm
from repoask.index import Index
from repoask.ingest import ChunkingConfig, load_repository
from repoask.pipeline import RAGPipeline
from repoask.pricing import embedding_cost
from repoask.report import render_markdown
from repoask.retrieve import HybridRetriever


def command_index(args: argparse.Namespace) -> int:
    chunks = load_repository(Path(args.repo), ChunkingConfig(args.max_lines, args.overlap))
    embedder = build_embedder(args.embedder)
    index = Index.build(chunks, embedder)
    index.save(Path(args.out))
    files = len({c.path for c in chunks})
    print(f"indexed {len(chunks)} chunks from {files} files with {embedder.name} -> {args.out}")
    if embedder.tokens_used:
        cost = embedding_cost(embedder.model, embedder.tokens_used)
        print(f"embedding tokens: {embedder.tokens_used} (${cost:.6f})")
    return 0


def load_pipeline(args: argparse.Namespace) -> RAGPipeline:
    index = Index.load(Path(args.index))
    embedder = build_embedder(args.embedder)
    retriever = HybridRetriever(index, embedder, mode=args.mode)
    return RAGPipeline(retriever, build_llm(args.llm), top_k=args.k)


def command_ask(args: argparse.Namespace) -> int:
    answer = load_pipeline(args).ask(args.question)
    if args.json:
        print(json.dumps(answer.to_dict(), indent=2, ensure_ascii=False))
        return 0
    print(answer.text)
    print()
    for citation in answer.citations:
        print(f"  - {citation}")
    return 0


def with_cache(llm: LLM, cache: str | None) -> LLM:
    return CachedLLM(llm, Path(cache)) if cache else llm


def command_eval(args: argparse.Namespace) -> int:
    cases = load_dataset(Path(args.dataset))
    pipeline = load_pipeline(args)
    report: dict[str, Any] = {
        "config": {
            "dataset": args.dataset,
            "embedder": pipeline.retriever.embedder.model,
            "llm": pipeline.llm.name,
            "judge": args.judge or "none",
            "k": args.k,
        },
        "retrieval": {},
    }
    for mode in ("bm25", "dense", "hybrid"):
        retriever = HybridRetriever(pipeline.retriever.index, pipeline.retriever.embedder, mode=mode)
        report["retrieval"][mode] = evaluate_retrieval(retriever, cases, args.k)
    if not args.retrieval_only:
        pipeline.llm = with_cache(pipeline.llm, args.cache)
        judge = with_cache(build_llm(args.judge), args.cache) if args.judge else None
        report["answers"] = evaluate_pipeline(pipeline, cases, judge)
    print(json.dumps(report, indent=2))
    if args.markdown:
        Path(args.markdown).write_text(render_markdown(report), encoding="utf-8")
    if args.min_hit is not None:
        hit = report["retrieval"][args.mode][f"hit@{args.k}"]
        if hit < args.min_hit:
            print(f"hit@{args.k}={hit} below threshold {args.min_hit}", file=sys.stderr)
            return 1
    return 0


def command_serve(args: argparse.Namespace) -> int:
    import uvicorn

    from repoask.api import create_app

    uvicorn.run(create_app(load_pipeline(args)), host=args.host, port=args.port)
    return 0


def add_query_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--index", default=".repoask")
    parser.add_argument("--embedder", default="hashing")
    parser.add_argument("--llm", default="claude")
    parser.add_argument("--mode", default="hybrid", choices=["hybrid", "bm25", "dense"])
    parser.add_argument("-k", type=int, default=6)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="repoask")
    sub = parser.add_subparsers(dest="command", required=True)

    index = sub.add_parser("index", help="chunk and embed a repository")
    index.add_argument("repo")
    index.add_argument("--out", default=".repoask")
    index.add_argument("--embedder", default="hashing")
    index.add_argument("--max-lines", type=int, default=60)
    index.add_argument("--overlap", type=int, default=10)
    index.set_defaults(func=command_index)

    ask = sub.add_parser("ask", help="ask a question")
    ask.add_argument("question")
    ask.add_argument("--json", action="store_true")
    add_query_options(ask)
    ask.set_defaults(func=command_ask)

    evaluate = sub.add_parser("eval", help="run the eval suite")
    evaluate.add_argument("dataset")
    evaluate.add_argument("--judge", default=None)
    evaluate.add_argument("--retrieval-only", action="store_true")
    evaluate.add_argument("--min-hit", type=float, default=None)
    evaluate.add_argument("--markdown", default=None, help="write the report as Markdown tables")
    evaluate.add_argument("--cache", default=None, help="JSONL file that stores completions across runs")
    add_query_options(evaluate)
    evaluate.set_defaults(func=command_eval)

    serve = sub.add_parser("serve", help="start the HTTP API")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    add_query_options(serve)
    serve.set_defaults(func=command_serve)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    code: int = args.func(args)
    return code


if __name__ == "__main__":
    raise SystemExit(main())
