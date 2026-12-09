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
#   make ask            send PROMPT to the LLM and print the answer, on the host (Task 4.1)
#   make fake-api       run the API on port 8001 with the fake LLM client, in Docker (Task 4.1)
#   make practice       run the UPDATE / ROLLBACK / DELETE practice in db/practice_4_1.sql (Task 4.1)
#   make ask-docs       answer QUESTION from the stored chunks with the LLM, in Docker (Task 4.2)
#   make bad-key-api    run the API on port 8002 with an invalid LLM key, in Docker (Task 4.2)
#   make alembic        run an Alembic command (CMD), optionally on database DB, in Docker (Task 4.2)
#   make tune-guardrail guardrail decisions for the tuning questions at several thresholds (Task 4.3)
#   make query-log      run the three query_log queries in db/query_log.sql (Task 4.3)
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
PROMPT ?= Explain in one sentence what a document chunk is.
QUESTION ?= How many annual leave days do employees get?
ARGS ?=
CMD ?= current
# Empty = the database from .env. Example: make alembic CMD="upgrade head" DB=docflow_scratch
DB ?=
REPORT ?= validation_report.json

# --locked fails if uv.lock does not match pyproject.toml.
RUFF = uv run --locked ruff

.PHONY: build test inventory validate report load evaluate ask fake-api practice ask-docs bad-key-api alembic tune-guardrail query-log up down psql seed inspect format lint format-check check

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

# Runs on the host so it reads LLM_* from .env. The key is never printed.
ask:
	uv run --locked python ask_llm.py "$(PROMPT)"

# api_fake.py replaces the real LLM client with FakeLLMClient (dependency override).
# In Docker so POST /ask can reach PostgreSQL. Stop with Ctrl+C.
fake-api: build
	docker compose run --rm -p 8001:8000 api uvicorn api_fake:app --host 0.0.0.0 --port 8000

# The real API with a wrong key, to see POST /ask return 502 without leaking anything.
bad-key-api: build
	docker compose run --rm -p 8002:8000 -e LLM_API_KEY=invalid-key-for-testing api

# In Docker: it reads chunks from PostgreSQL and LLM_* from .env.
ask-docs: build
	docker compose run --rm api python ask_docs.py "$(QUESTION)" $(ARGS)

alembic: build
	docker compose run --rm $(if $(DB),-e POSTGRES_DB=$(DB)) api alembic $(CMD)

# Search and guardrail only, never the LLM. In Docker: it reads chunks from PostgreSQL.
tune-guardrail: build
	docker compose run --rm api python tune_guardrail.py $(ARGS)

query-log:
	docker compose exec -T postgres sh -c 'exec psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"' < db/query_log.sql

# -e prints each statement before its result. Errors do not stop the script (the
# foreign-key error is expected), and the script cleans up its DOC-TEST rows.
practice:
	docker compose exec -T postgres sh -c 'exec psql -e -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"' < db/practice_4_1.sql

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
