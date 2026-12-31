.PHONY: help next install migrate run test lint format check docker-build docker-up docker-down

PYTHON ?= python
COMPOSE = docker compose -f ../infra/docker/docker-compose.yml

help:  ## Show this help
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*## /\t/' | expand -t 16

next:  ## Show the next step of the development plan
	@$(PYTHON) scripts/next_step.py

install:  ## Install development dependencies
	$(PYTHON) -m pip install -r requirements/development.txt

migrate:  ## Apply database migrations
	$(PYTHON) manage.py migrate

run:  ## Start the development server on port 8001
	$(PYTHON) manage.py runserver 8001

test:  ## Run all tests
	$(PYTHON) manage.py test

lint:  ## Check code style
	ruff check .
	ruff format --check .

format:  ## Fix code style
	ruff check --fix .
	ruff format .

check: lint test  ## Run everything CI runs
	$(PYTHON) manage.py check
	$(PYTHON) manage.py makemigrations --check --dry-run

docker-build:  ## Build the Docker image
	$(COMPOSE) build

docker-up:  ## Start the container
	$(COMPOSE) up -d

docker-down:  ## Stop the container and keep its data
	$(COMPOSE) down
