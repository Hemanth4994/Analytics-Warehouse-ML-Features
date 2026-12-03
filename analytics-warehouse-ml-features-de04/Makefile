.PHONY: init-data init-synthetic load-postgres run-dbt build-features materialize-dagster test up down

PYTHON ?= python

init-data:
	$(PYTHON) -m src.data.load_olist_data

init-synthetic:
	$(PYTHON) -m src.data.generate_retail_data

load-postgres:
	$(PYTHON) -m src.data.warehouse_loader

run-dbt:
	$(PYTHON) -m src.data.dbt_runner

build-features:
	$(PYTHON) -m src.features.build_and_materialize_features

materialize-dagster:
	dagster asset materialize --select "raw_retail_tables,dbt_star_schema,feast_ml_features" -m dagster_project.definitions -d .

test:
	PYTHONPATH=. $(PYTHON) -m unittest discover -v tests

up:
	docker compose up -d

down:
	docker compose down -v
