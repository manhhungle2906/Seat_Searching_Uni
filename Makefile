# CampusReserve - common commands

.PHONY: up down logs seed migrate test e2e concurrency replication frontend-build

up:            ## Build and start all 9 containers
	docker compose up -d --build

down:          ## Stop the stack
	docker compose down

logs:          ## Follow backend logs
	docker compose logs -f backend

migrate:       ## Apply SQL migrations to every database
	./scripts/apply-migrations.sh

seed:          ## Load demo data
	cd backend && .venv/bin/python ../database/seeds/seed.py

test:          ## Run the backend pytest suite (needs the stack up)
	cd backend && API_BASE=http://127.0.0.1:8100 .venv/bin/pytest -q

e2e:           ## End-to-end API scenario
	python3 scripts/api-e2e.py

concurrency:   ## Prove double-booking is prevented under concurrency
	python3 scripts/api-concurrency.py

replication:   ## Prove WAL streaming replication
	./scripts/verify-replication.sh

frontend-build: ## Type-check and build the frontend
	cd frontend && npm run build
