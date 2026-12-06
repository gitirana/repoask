from repoask.evals import EvalCase, answer_metrics, evaluate_pipeline, evaluate_retrieval, retrieval_metrics
from repoask.generate import build_prompt, extract_citations
from repoask.models import Answer, Chunk, Hit


def make_hit(path: str, start: int = 1, end: int = 10) -> Hit:
    return Hit(Chunk(f"{path}{start}", path, start, end, "text", "code"), 1.0)


def test_extract_citations_maps_numbers_to_files_and_ignores_unknown():
    hits = [make_hit("a.py"), make_hit("b.md", 3, 9)]
    assert extract_citations("Uses X [2]. Also Y [1][2]. Bogus [7].", hits) == ["b.md:3-9", "a.py:1-10"]


def test_prompt_numbers_blocks_with_citations():
    prompt = build_prompt("why?", [make_hit("a.py")])
    assert prompt.startswith("[1] a.py:1-10")
    assert prompt.rstrip().endswith("Answer with citations:")


def test_retrieval_metrics():
    hits = [make_hit("docs/x.md"), make_hit("src/auth/session.py")]
    metrics = retrieval_metrics(hits, ["src/auth"])
    assert metrics == {"hit": 1.0, "recall": 1.0, "mrr": 0.5}


def test_answer_metrics_reward_abstention_on_unanswerable():
    answer = Answer("q", "I could not find this in the repository.", [], [])
    assert answer_metrics(answer, EvalCase("q", answerable=False)) == {"abstention": 1.0}


def test_pipeline_answers_with_citation(pipeline):
    answer = pipeline.ask("What is the tax rate on invoices?")
    assert answer.citations
    assert answer.hits[0].chunk.path == "src/billing/invoice.py"


def test_end_to_end_eval(pipeline):
    cases = [
        EvalCase("What is the invoice tax rate?", ["src/billing"]),
        EvalCase("How long until a session expires?", ["src/auth", "specs/001-auth"]),
        EvalCase("Which port does the API listen on?", ["README.md"]),
    ]
    retrieval = evaluate_retrieval(pipeline.retriever, cases, k=4)
    assert retrieval["hit@4"] == 1.0
    answers = evaluate_pipeline(pipeline, cases)
    assert answers["cited"] == 1.0
