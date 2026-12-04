.PHONY: install format format-check lint typecheck test build check

install:
	uv sync --locked

format:
	uv run ruff format src tests scripts

format-check:
	uv run ruff format --check src tests scripts

lint:
	uv run ruff check src tests scripts

typecheck:
	uv run mypy src/apex_runtime

test:
	uv run pytest --cov=apex_runtime --cov-report=term-missing

build:
	uv build

check: format-check lint typecheck test build
