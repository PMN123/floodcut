PYTHON ?= .venv/bin/python
PYTHON3 ?= python3
PORT ?= 5173

.PHONY: help setup demo test verify bench api web ingest db-up db-init

help:
	@printf '%s\n' \
		'make setup    Create .venv and install Python and web dependencies' \
		'make demo     Start the offline replay on 127.0.0.1 (PORT=5173)' \
		'make test     Run the Python and Node tests' \
		'make verify   Test, build the client and compare routing with NetworkX' \
		'make bench    Time the two routing implementations' \
		'See docs/RUNBOOK.md for development, network feeds and optional PostGIS.'

setup:
	"$(PYTHON3)" -m venv .venv
	.venv/bin/python -m pip install -r api/requirements.txt
	cd web && npm ci

demo:
	@PYTHON="$(PYTHON)" ./scripts/start-demo.sh --port "$(PORT)"

test:
	"$(PYTHON)" -m pytest -q api
	cd web && npm test
	node --test tests/california.test.cjs

verify: test
	cd web && VITE_API_URL=/api npm run build
	"$(PYTHON)" benchmarks/evaluate.py

bench:
	@"$(PYTHON)" benchmarks/bench.py

# Separate development servers share the configured persistent store.
api:
	"$(PYTHON)" -m uvicorn floodcut.main:app --app-dir api --host 127.0.0.1 --port 8000 --reload --reload-dir api

web:
	cd web && VITE_API_URL=http://127.0.0.1:8000 npm run dev -- --host 127.0.0.1 --port "$(PORT)" --strictPort

# Optional. These commands contact upstream services or run local infrastructure.
ingest:
	"$(PYTHON)" ingest/fetch_rtfi.py
	"$(PYTHON)" ingest/fetch_usgs.py --region monroe_in
	"$(PYTHON)" ingest/fetch_nws.py --region monroe_in

db-up:
	docker compose up -d --wait db

db-init:
	PGPASSWORD=floodcut psql -X -v ON_ERROR_STOP=1 -h 127.0.0.1 -p 5433 -U floodcut -d floodcut -f api/db/schema.sql
