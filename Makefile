# Handy commands. Run `make help` to list them.
.PHONY: help install migrate api web dev phone test lint format

help:
	@echo "make install  - install API and web dependencies"
	@echo "make migrate  - create or update the database tables"
	@echo "make dev      - start the API (port 8000) and the web app (port 3000)"
	@echo "make api      - start only the API"
	@echo "make web      - start only the web app"
	@echo "make test     - run the API tests"
	@echo "make lint     - check the API and web code style"
	@echo "make format   - fix the API code style"
	@echo "make phone    - start API, web and Cloudflare tunnels for phone testing"

install:
	pip install -r api/requirements.txt
	cd web && npm install

migrate:
	alembic upgrade head

api:
	uvicorn api.app.main:app --reload --port 8000

web:
	cd web && npm run dev

# Two servers at once. Press Ctrl+C once to stop both.
dev:
	$(MAKE) -j2 api web
# API, web and both tunnels. Press Ctrl+C once to stop everything.
phone:
	bash scripts/phone.sh	

test:
	python -m pytest api/tests -q

lint:
	ruff check .
	ruff format --check .
	cd web && npm run lint

format:
	ruff check . --fix
	ruff format .