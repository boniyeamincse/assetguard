.PHONY: help next progress db-up db-down install tools migrate run worker test lint format docs-check license-check check docker-build docker-up docker-down

PYTHON ?= python
DEV_DB = docker compose -f ../infra/docker/dev-db.yml
COMPOSE = docker compose -f ../infra/docker/docker-compose.yml

help:  ## Show this help
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*## /\t/' | expand -t 16

next:  ## Show the current step, its details and the last log entry
	@$(PYTHON) scripts/next_step.py

progress:  ## Update the summary in TASKS.md
	@$(PYTHON) scripts/next_step.py --update

install:  ## Install development dependencies
	$(PYTHON) -m pip install -r requirements/development.txt

tools:  ## Download the scanning tools (about 50 MB) and check them
	$(PYTHON) scripts/install_tools.py

db-up:  ## Start the development database
	$(DEV_DB) up -d --wait

db-down:  ## Stop the development database and keep its data
	$(DEV_DB) down

migrate:  ## Apply database migrations
	$(PYTHON) manage.py migrate

run:  ## Start the development server on port 8001
	$(PYTHON) manage.py runserver 8001

worker:  ## Run background and scheduled jobs until stopped
	$(PYTHON) manage.py procrastinate worker --queues scans,maintenance

test:  ## Run all tests (needs db-up)
	$(PYTHON) manage.py test

lint:  ## Check code style
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .

format:  ## Fix code style
	$(PYTHON) -m ruff check --fix .
	$(PYTHON) -m ruff format .

docs-check:  ## Check documentation links and module pages
	$(PYTHON) scripts/check_docs.py

license-check:  ## Check the licenses of installed packages
	$(PYTHON) scripts/check_licenses.py

check: lint test docs-check license-check  ## Run everything CI runs
	$(PYTHON) manage.py check
	$(PYTHON) manage.py makemigrations --check --dry-run

docker-build:  ## Build the Docker image
	$(COMPOSE) build

docker-up:  ## Start the container
	$(COMPOSE) up -d

docker-down:  ## Stop the container and keep its data
	$(COMPOSE) down
