# ledger

Personal ledger API. Accounts, types, categories, transactions, and balances.

## Run

Install [uv](https://docs.astral.sh/uv/) and Docker.

```bash
uv sync
cp .env.example .env
docker compose up -d
uv run alembic upgrade head
PYTHONPATH=src uv run uvicorn routes:app --reload
```

Open http://127.0.0.1:8000/docs.

Tests:

```bash
uv run pytest
```
