.PHONY: init check up down logs
check:
	python3 tests/test_quality_review.py
	python3 tests/test_qualitypilot.py
	@if [ -f docker-compose.yml ] && [ -f .env ]; then docker compose config --quiet; fi

init:
	python3 scripts/init_local.py
up:
	@test -f docker-compose.yml && test -f .env || { echo "Read docs/WINDOWS.md first."; exit 1; }
	docker compose up -d --build
down:
	@test -f docker-compose.yml || exit 1
	docker compose down
logs:
	@test -f docker-compose.yml || exit 1
	docker compose logs --tail 60 api worker web
