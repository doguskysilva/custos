# Custos

A study of event-driven architecture around financial transactions and fraud
analysis, built with Python and FastAPI.

## About the name

*Custos* is the Latin word for a guardian, keeper, or watchman — the one posted
to watch over something and to notice when it is in danger. That is the role
this project is meant to play: keeping watch over financial transactions, so
that fraud is caught before a transaction is approved.

## Status

This is an early skeleton. Only the `transactions` service has business logic:
it accepts a transaction and stores it as `in_progress`. There is no message
broker or communication between the services yet, so the event-driven part is
still to be built.

## Services

| Service          | Port | Current behavior                              |
| ---------------- | ---- | --------------------------------------------- |
| `transactions`   | 8081 | Creates transactions and reports its version  |
| `fraud-analyzer` | 8082 | Reports its name and version                  |
| `notifications`  | 8083 | Reports its name and version                  |

Every service exposes `GET /` and `GET /version`.

## Running

Each service is a separate [uv](https://docs.astral.sh/uv/) project pinned to
Python 3.12 (see `.python-version`) and locked in its own `uv.lock`. Docker
Compose builds the services from those lockfiles:

```sh
docker compose up --build
```

To run one service locally instead, from its folder:

```sh
cd transactions
uv sync
uv run uvicorn src.main:app --reload
```

The interactive API documentation of each service is served at `/docs`, for
example `http://localhost:8081/docs`.

## API

`POST /transactions` on the `transactions` service:

```json
{
  "customer_id": "a80fdc63-d71f-4a4e-a697-f607b940c0ae",
  "amount": 42,
  "origin": "app"
}
```

`amount` is an integer. The response adds the transaction `id` and its `status`.

Transactions are stored in SQLite at `resources/transactions.db`, inside the
service folder. The folder and the table are created when the service starts.

## Tests

Every service has tests. To run one, from its folder:

```sh
cd transactions
uv sync
uv run python -m pytest
```

Lint and format each service with [Ruff](https://docs.astral.sh/ruff/), run
from its folder: `uv run ruff check` and `uv run ruff format`.

The `transactions` tests use an in-memory SQLite database.

GitHub Actions (`.github/workflows/ci.yml`) runs these checks for every
service on pull requests and pushes to `main`: `uv sync --locked`, Ruff lint and
format check, pytest, and `docker build`.

## License

[Apache License 2.0](LICENSE)
