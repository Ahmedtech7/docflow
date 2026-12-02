# DocFlow developer commands.
#
#   make build          build the Docker image
#   make test           run the pytest suite in Docker
#   make inventory      inventory summary of INPUT, in Docker
#   make validate       validation summary of INPUT, in Docker
#   make report         validate INPUT and save reports/$(REPORT) on the host, in Docker
#   make load           load and normalize the text of INPUT's accepted documents, in Docker
#   make up / make down start / stop the API and PostgreSQL (data volume is kept)
#   make psql           open psql in the postgres container (or pipe SQL into it)
#   make seed           create the chunks table and store sample chunks (Task 3.3)
#   make inspect        run the JOIN / COUNT / WHERE queries in db/inspect.sql (Task 3.4)
#   make evaluate       Hit Rate@3 for two chunking configurations, in Docker (Task 3.4)
#
#   make format         format the Python files (changes files)
#   make lint           check lint rules (never changes files)
#   make format-check   check formatting (never changes files; used by CI)
#   make check          lint + format-check + test
#
# Docker targets need Docker. Ruff targets need uv and run on the host, because
# formatting must edit the files in your checkout.
#
# Override the input or report name: make report INPUT=data/validation_sample.json REPORT=my_check.json

INPUT  ?= data/sample_metadata.json
REPORT ?= validation_report.json

# --locked fails if uv.lock does not match pyproject.toml.
RUFF = uv run --locked ruff

.PHONY: build test inventory validate report load evaluate up down psql seed inspect format lint format-check check

build:
	docker compose build

# Docker targets rebuild first (cached, so fast) so they never test stale code.
test: build
	docker compose run --rm test

inventory: build
	docker compose run --rm inventory python inventory.py $(INPUT)

validate: build
	docker compose run --rm inventory python inventory.py $(INPUT) --validate

# --user writes the report as your host user instead of the container user.
report: build
	mkdir -p reports
	docker compose run --rm --user "$$(id -u):$$(id -g)" inventory \
		python inventory.py $(INPUT) --validate --output reports/$(REPORT)

load: build
	docker compose run --rm inventory python inventory.py $(INPUT) --load

evaluate: build
	docker compose run --rm inventory python evaluate.py

up:
	docker compose up --build -d
	docker compose ps

psql:
	docker compose exec postgres sh -c 'exec psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

# Safe to run again: tables are created only if missing, existing rows are kept.
seed:
	docker compose exec -T postgres sh -c 'exec psql -v ON_ERROR_STOP=1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"' < db/schema.sql
	uv run --locked python seed_sql.py | docker compose exec -T postgres sh -c 'exec psql -v ON_ERROR_STOP=1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

inspect:
	docker compose exec -T postgres sh -c 'exec psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"' < db/inspect.sql

# Keeps the pgdata volume. Delete it only on purpose: docker compose down -v
down:
	docker compose down

format:
	$(RUFF) format .
	$(RUFF) check --select I --fix .

lint:
	$(RUFF) check .

format-check:
	$(RUFF) format --check --diff .

check: lint format-check test
