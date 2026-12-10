# Amateur League API

REST API для управления любительской футбольной лигой.

## Возможности

- Добавление, просмотр и удаление команд.
- Регистрация результатов футбольных матчей.
- Просмотр списка матчей.
- Автоматический расчёт турнирной таблицы.
- Проверка корректности входных данных.
- Автоматические тесты.

## Технологии

- Python 3.14
- FastAPI
- SQLite
- Pydantic
- Pytest
- Docker
- GitHub Actions
- GitHub Pages
- GitHub Container Registry

## Запуск через Docker

Загрузить образ:

```bash
docker pull ghcr.io/tigran420/amateur-league-server:latest
```

Запустить приложение:

```bash
docker run -d \
  --name amateur-league-api \
  -p 8000:8000 \
  -v amateur_league_data:/app/data \
  ghcr.io/tigran420/amateur-league-server:latest
```

Проверить API:

```bash
curl http://localhost:8000/health/ready
```

Документация:

- Swagger UI: http://localhost:8000/docs
- OpenAPI JSON: http://localhost:8000/openapi.json

## Локальный запуск

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

## Автоматические тесты

```bash
python -m pytest -v
```

## Документация проекта

Статическая документация публикуется через GitHub Pages.

## Репозиторий

https://github.com/tigran420/amateur-league-server
