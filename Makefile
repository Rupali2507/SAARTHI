.PHONY: install run test lint format check

install:
	pip install -r api/requirements.txt

run:
	uvicorn api.app.main:app --reload

test:
	python -m pytest api/tests/ -v

lint:
	ruff check api/

format:
	ruff check api/ --fix
	ruff format api/

check:
	ruff check api/
	ruff format --check api/
	python -m pytest api/tests/ -v
