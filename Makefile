.PHONY: install test lint verify

install:
	python -m pip install -e ".[dev]"

test:
	python -m pytest

lint:
	python -m ruff check .

verify:
	python -m layer9db verify
