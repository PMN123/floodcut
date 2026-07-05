.PHONY: db-up db-init api web test ingest seed

db-up:
	docker compose up -d db

db-init:
	PGPASSWORD=floodcut psql -h localhost -p 5433 -U floodcut -d floodcut -f api/db/schema.sql

seed:
	cd api && python -m floodcut.seed

api:
	cd api && uvicorn floodcut.main:app --reload --port 8000

web:
	cd web && npm run dev

test:
	cd api && python -m pytest -q

ingest:
	python ingest/fetch_usgs.py --region erwin_tn && python ingest/fetch_rtfi.py && python ingest/fetch_nws.py --region erwin_tn
