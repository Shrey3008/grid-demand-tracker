# Shortcuts. Type `make run` in this folder.
.PHONY: run test psql down reset

run:     ## Run the whole pipeline, one step at a time: ingest -> dbt -> export
	docker compose build
	docker compose up -d --wait db
	docker compose run --rm --no-deps ingest
	docker compose run --rm --no-deps dbt
	docker compose run --rm --no-deps export

test:    ## Run the Python unit tests inside Docker
	docker compose run --rm --no-deps ingest pytest -q

psql:    ## Open a SQL prompt on the database
	docker compose exec db psql -U grid -d grid

down:    ## Stop the database (data is kept)
	docker compose down

reset:   ## Stop everything and DELETE the database volume
	docker compose down -v
