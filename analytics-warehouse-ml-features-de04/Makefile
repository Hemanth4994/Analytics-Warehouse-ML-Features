.PHONY: init-data test build-features up down

init-data:
	python3 src/data/generate_retail_data.py

build-features:
	python3 src/features/build_and_materialize_features.py

test:
	PYTHONPATH=. python3 -m unittest discover -v tests

up:
	docker compose up -d

down:
	docker compose down -v
