.PHONY: seed test run
seed:
	uv run --frozen python -m bank.seed
test:
	uv run --frozen ruff check .
	uv run --frozen ruff format --check .
	uv run --frozen pytest -q
run: seed
	uv run --frozen uvicorn app.main:app --no-access-log
