@echo off
REM AI Media Watch — запуск API на http://localhost:8088 (замена `make media` для Windows)
REM Перед запуском подними инфраструктуру:
REM   docker compose -f infra/docker-compose.yml up -d qdrant neo4j postgres

set ENABLE_LLM=false
set QDRANT_URL=http://localhost:6333
set NEO4J_URI=bolt://localhost:7687
set NEO4J_PASSWORD=finguard_pass
set DATABASE_URL=postgresql+asyncpg://finguard:finguard_pass@localhost:5433/finguard

uv run uvicorn apps.media_watch.app:app --host 0.0.0.0 --port 8088
