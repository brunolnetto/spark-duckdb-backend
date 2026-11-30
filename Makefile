.DEFAULT_GOAL := help

COMPOSE_PROJECT_NAME ?= spark-duckdb-backend
SPARK_WORKERS ?= 2
S ?=
COMPOSE = docker compose --project-name "$(COMPOSE_PROJECT_NAME)" --env-file versions.env --env-file .env -f compose.yaml

-include .env
export

.PHONY: help doctor setup build up wait status logs down restart builder

help:
	@printf '%s\n' \
	  'spark-duckdb-backend' \
	  '' \
	  '  make doctor   - check local Docker / Compose / curl / jq prerequisites' \
	  '  make setup    - create .env if absent, validate Compose and build images' \
	  '  make build    - build Spark runtime and isolated sbt builder images' \
	  '  make up       - start master, workers and history server; wait for all workers' \
	  '  make status   - show Compose state and local UI endpoints' \
	  '  make logs S=  - follow all logs or one service' \
	  '  make builder  - open a disposable shell in the builder container' \
	  '  make down     - stop containers and remove the project network; keep volumes' \
	  '  make restart  - down followed by up' \
	  '' \
	  'The extension is disabled by default. See long-term-prompt.md before enabling offload.'

doctor:
	@command -v docker >/dev/null || { echo 'Missing docker CLI' >&2; exit 1; }
	@docker compose version >/dev/null || { echo 'Docker Compose v2 plugin is required' >&2; exit 1; }
	@command -v curl >/dev/null || { echo 'Missing curl' >&2; exit 1; }
	@command -v jq >/dev/null || { echo 'Missing jq (used to count registered Spark workers)' >&2; exit 1; }
	@docker info >/dev/null || { echo 'Docker daemon is not reachable' >&2; exit 1; }
	@echo 'Docker, Compose, curl, jq and daemon: OK'

.env:
	@cp .env.example .env
	@chmod 600 .env
	@echo 'Created .env from .env.example (existing .env is never overwritten)'

setup: doctor .env
	$(COMPOSE) config --quiet
	$(COMPOSE) build spark-master builder

build: doctor .env
	$(COMPOSE) build spark-master builder

up: doctor .env
	$(COMPOSE) up -d --scale spark-worker=$(SPARK_WORKERS)
	./scripts/wait-cluster.sh

wait: .env
	./scripts/wait-cluster.sh

status: .env
	$(COMPOSE) ps
	@echo "Spark master:  http://127.0.0.1:$${SPARK_MASTER_UI_PORT:-8080}"
	@echo "History UI:    http://127.0.0.1:$${SPARK_HISTORY_UI_PORT:-18080}"

logs: .env
	$(COMPOSE) logs --tail=200 --follow $(S)

builder: .env
	$(COMPOSE) --profile tools run --rm builder bash

down: .env
	$(COMPOSE) down --remove-orphans

restart:
	$(MAKE) down
	$(MAKE) up
