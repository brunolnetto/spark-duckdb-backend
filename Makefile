.DEFAULT_GOAL := help

COMPOSE_PROJECT_NAME ?= spark-duckdb-backend
SPARK_WORKERS ?= 2
S ?=
FORCE ?=

# Include local overrides only when they already exist. This prevents make from
# creating .env as a side effect of help/doctor/destroy.
ifneq ($(wildcard .env),)
include .env
endif
export

COMPOSE = docker compose --project-name "$(COMPOSE_PROJECT_NAME)" --env-file versions.env --env-file .env -f compose.yaml
COMPOSE_RUN_BUILDER = $(COMPOSE) --profile tools run --rm --no-deps -T builder

.PHONY: help doctor setup build up wait status logs down destroy verify-clean restart builder test-readiness

help:
	@printf '%s\n' \
	  'spark-duckdb-backend' \
	  '' \
	  '  make doctor       - check local Docker / Compose / curl / jq prerequisites' \
	  '  make setup        - create .env if absent, validate Compose, build images and extension' \
	  '  make build        - build runtime/builder images, run tests and assemble the extension' \
	  '  make up           - start master, workers and history server; wait for all workers' \
	  '  make wait         - wait for the configured number of ALIVE workers' \
	  '  make status       - show Compose state, worker registration and local UI endpoints' \
	  '  make logs S=      - follow all logs or one service' \
	  '  make builder      - open a disposable shell in the builder container' \
	  '  make down         - stop containers and remove the project network; keep volumes' \
	  '  make destroy      - remove only Docker resources labelled for this project and build outputs' \
	  '  make verify-clean - fail if labelled project containers, networks, volumes or images remain' \
	  '  make restart      - down followed by up' \
	  '  make test-readiness - test readiness/status failure handling with a mocked master API' \
	  '' \
	  'destroy requires typing the Compose project name, unless FORCE=1 is supplied.' \
	  'The extension is disabled by default. See long-term-prompt.md before enabling offload.'

doctor:
	@command -v docker >/dev/null || { echo 'Missing docker CLI' >&2; exit 1; }
	@docker compose version >/dev/null || { echo 'Docker Compose v2 plugin is required' >&2; exit 1; }
	@command -v curl >/dev/null || { echo 'Missing curl' >&2; exit 1; }
	@command -v jq >/dev/null || { echo 'Missing jq (used to inspect Spark worker registration)' >&2; exit 1; }
	@docker info >/dev/null || { echo 'Docker daemon is not reachable' >&2; exit 1; }
	@echo "Docker, Compose, curl, jq and daemon: OK ($$(uname -s)/$$(uname -m))"

.env:
	@umask 077; cp -n .env.example .env
	@echo 'Created .env from .env.example (existing .env is never overwritten)'

setup: doctor .env
	$(COMPOSE) config --quiet
	$(MAKE) build

build: doctor .env
	$(COMPOSE) build spark-master builder
	$(COMPOSE_RUN_BUILDER) sbt test extension/assembly

up: doctor .env
	$(COMPOSE) up -d --scale spark-worker=$(SPARK_WORKERS)
	./scripts/wait-cluster.sh

wait: .env
	./scripts/wait-cluster.sh

status: .env
	$(COMPOSE) ps
	./scripts/cluster-status.sh

logs: .env
	$(COMPOSE) logs --tail=200 --follow $(S)

builder: .env
	$(COMPOSE) --profile tools run --rm builder bash

down: .env
	$(COMPOSE) down --remove-orphans

destroy:
	@FORCE="$(FORCE)" COMPOSE_PROJECT_NAME="$(COMPOSE_PROJECT_NAME)" ./scripts/project-cleanup.sh destroy

verify-clean:
	@COMPOSE_PROJECT_NAME="$(COMPOSE_PROJECT_NAME)" ./scripts/project-cleanup.sh verify-clean

restart:
	$(MAKE) down
	$(MAKE) up

test-readiness:
	bash scripts/test-readiness.sh
