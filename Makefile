.PHONY: setup data up backfill marts findings dashboard day test lint down
-include .env
export

setup:            ## Python environment for the pipeline, tests and analysis
	python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
	test -f .env || cp .env.example .env

data:             ## Download the source file and check its checksum
	.venv/bin/python -m pipeline.download

up:               ## Start ClickHouse, Airflow and Superset
	docker compose up -d --build --wait

backfill:         ## Load the whole history, one partition per day
	.venv/bin/python -m pipeline.load

marts:            ## Build and test all dbt models
	cd dbt && ../.venv/bin/dbt build --profiles-dir . --full-refresh

findings:         ## Recompute the numbers and figures of the README
	.venv/bin/python -m analysis.findings

dashboard:        ## Create the Superset dashboard
	.venv/bin/python superset/build_dashboard.py

day:              ## Run the Airflow DAG for one day: make day DAY=2020-11-23
	docker compose exec airflow airflow dags test product_analytics_daily $(DAY)

test:             ## Unit tests; the integration tests need a disposable ClickHouse (see README)
	.venv/bin/python -m pytest -q

lint:
	.venv/bin/ruff check . && .venv/bin/ruff format --check .

down:             ## Stop the services and keep the data
	docker compose down
