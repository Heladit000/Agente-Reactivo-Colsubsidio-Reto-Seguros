.PHONY: help install test test-cov lint clean db-setup db-check db-reset run-term run-http whatsapp-setup whatsapp-up email-up motor-setup motor-up all-up

PYTHON := .venv/bin/python
PIP := .venv/bin/pip
PYTEST := .venv/bin/pytest
ROOT := $(shell pwd)

MOTOR_DIR := services/motor
MOTOR_PYTHON := $(MOTOR_DIR)/.venv/bin/python

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-18s\033[0m %s\n", $$1, $$2}'

install: ## Create venv and install dependencies
	python3 -m venv .venv
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"

test: ## Run all tests
	$(PYTEST) tests/ -v

test-cov: ## Run tests with coverage report
	$(PYTEST) tests/ -v --cov=src --cov-report=term-missing

lint: ## Run linting (ruff)
	$(PYTHON) -m ruff check src/ tests/ --fix
	$(PYTHON) -m ruff format src/ tests/ --check

format: ## Auto-format code
	$(PYTHON) -m ruff format src/ tests/

clean: ## Remove build artifacts and cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true

db-setup: ## Print command to create local PostgreSQL role + database
	@echo "Run this ONCE to create the lmg role (requires sudo):"
	@echo ""
	@echo "  sudo -u postgres psql -f scripts/setup-db.sql"
	@echo ""
	@echo "Then verify with: make db-check"

db-check: ## Verify PostgreSQL connection and schema
	@PYTHONPATH=. $(PYTHON) scripts/db_check.py

db-reset: ## Drop ALL tables and recreate schema (requires RESET_DB=yes)
	@if [ "$$RESET_DB" != "yes" ]; then \
		echo "⚠️  This destroys ALL data. Run with: RESET_DB=yes make db-reset"; \
		exit 1; \
	fi
	@echo "Dropping all tables..."
	@psql -d colsubsidio -c "DROP TABLE IF EXISTS payment_tokens, verification_tokens, agent_questions, conversation_pipeline, conversions, chat_messages, user_profiles, users CASCADE;" 2>/dev/null
	@echo "Re-running schema..."
	@PYTHONPATH=. $(PYTHON) scripts/db_check.py
	@echo "✅ Database reset complete"

run-term: ## Run agent in terminal mode
	$(PYTHON) -m src.main --mode terminal

run-http: ## Run agent as HTTP server (port 8000)
	$(PYTHON) -m src.main --mode http --host 0.0.0.0 --port 8000

whatsapp-setup: ## Install Node.js WhatsApp service deps
	cd services/whatsapp-js && npm install

whatsapp-up: ## Start WhatsApp service via whatsapp-web.js (port 8001)
	cd services/whatsapp-js && node index.js

whatsapp-py: ## [Legacy] Start Python/Playwright WhatsApp service
	cd services/whatsapp && $(ROOT)/$(PYTHON) main.py

email-up: ## Start Email service (default port 8002, override with PORT=)
	@echo "Installing Email service deps..."
	@$(PIP) install -r services/email/requirements.txt -q 2>/dev/null || true
	cd services/email && $(ROOT)/$(PYTHON) main.py

all-up: ## Start agent + WhatsApp + Email + Motor (four terminals needed)
	@echo "Start each in a separate terminal:"
	@echo "  1. make run-http       # agent on :8000"
	@echo "  2. make whatsapp-up    # WhatsApp on :8001"
	@echo "  3. make email-up       # Email on :8002"
	@echo "  4. make motor-up       # Motor on :8003"

motor-setup: ## Install motor dependencies and create DB
	@echo "Setting up motor..."
	cd $(MOTOR_DIR) && python3 -m venv .venv 2>/dev/null || true
	cd $(MOTOR_DIR) && .venv/bin/pip install -r requirements.txt -q
	cd $(MOTOR_DIR) && .venv/bin/python scripts/crear_db.py

motor-up: ## Start recommendation motor API (port 8003)
	cd $(MOTOR_DIR) && MOTOR_PORT=8003 .venv/bin/python server.py

deps: ## Show installed dependencies
	$(PIP) list
