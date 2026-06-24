@echo off
REM Накатить миграции БД с хоста (Postgres проброшен на localhost:5433)
REM Контейнер Postgres должен быть запущен:
REM   docker compose -f infra/docker-compose.yml up -d postgres

set DATABASE_URL=postgresql+asyncpg://finguard:finguard_pass@localhost:5433/finguard
uv run alembic upgrade head
