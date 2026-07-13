.PHONY: help up dev build test lint

help:  ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-8s\033[0m %s\n", $$1, $$2}'

up:  ## Start probe bot + worker + Postgres (Docker)
	docker compose up --build bot bot_worker

dev:  ## Run the frontend dev server (Vite)
	npm run dev

build:  ## Build the frontend
	npm run build

test:  ## Run the backend and probe-bot test suites
	cd backend && pytest
	cd backend-bot && pytest
