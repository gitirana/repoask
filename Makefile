.PHONY: install lint format typecheck test eval check

install:
	pip install -e ".[api,dev]"
	pre-commit install --hook-type pre-commit --hook-type commit-msg

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .
	ruff check --fix .

typecheck:
	mypy src

test:
	pytest --cov=repoask --cov-report=term-missing

eval:
	repoask index . --out .repoask
	repoask eval evals/self.jsonl --index .repoask --llm extractive -k 5 --retrieval-only --min-hit 0.55

check: lint typecheck test eval
