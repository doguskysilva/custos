# Custos

A study of event-driven architecture around financial transactions and fraud
analysis, built with Python and FastAPI.

## About the name

*Custos* is the Latin word for a guardian, keeper, or watchman — the one posted
to watch over something and to notice when it is in danger. That is the role
this project is meant to play: keeping watch over financial transactions, so
that fraud is caught before a transaction is approved.

## Status

This is an early skeleton. `transactions` stores each transaction, asks
`fraud-analyzer` whether to approve it over HTTP, and records the answer.
`fraud-analyzer` applies a simple amount rule. There is no message broker yet,
so the event-driven part is still to be built, and `notifications` does not
take part in the flow.

## Services

| Service          | Port | Current behavior                                          |
| ---------------- | ---- | --------------------------------------------------------- |
| `transactions`   | 8081 | Creates transactions, asks `fraud-analyzer` to approve them |
| `fraud-analyzer` | 8082 | Analyses a transaction and answers approved or discarded  |
| `notifications`  | 8083 | Reports its name and version                              |

Every service exposes `GET /` and `GET /version`.

## Flow

1. A client calls `POST /transactions` on `transactions`.
2. `transactions` stores the transaction with status `in_progress`.
3. `transactions` calls `POST /analyses` on `fraud-analyzer` with a 2 second
   timeout.
4. `fraud-analyzer` answers `discarded` when the amount is above the limit,
   otherwise `approved`. It stores and publishes nothing.
5. `transactions` saves that status and returns `201` with the final status.

If `fraud-analyzer` is unreachable, times out, returns an error, or returns an
invalid body, `transactions` logs a warning, keeps the status `in_progress`, and
still returns `201`.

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

`POST /analyses` on the `fraud-analyzer` service takes the transaction
`transaction_id`, `customer_id`, `amount` and `origin`, and answers:

```json
{ "transaction_id": 1, "status": "approved" }
```

Transactions are stored in SQLite at `resources/transactions.db`, inside the
service folder. The folder and the table are created when the service starts.

## Configuration

Settings are read from environment variables.

| Service          | Variable              | Default                       |
| ---------------- | --------------------- | ----------------------------- |
| `transactions`   | `DATABASE_URL`        | `sqlite:///resources/transactions.db` |
| `transactions`   | `FRAUD_ANALYZER_URL`  | `http://localhost:8082`       |
| `transactions`   | `FRAUD_ANALYZER_TIMEOUT` | `2.0` seconds              |
| `fraud-analyzer` | `AMOUNT_LIMIT`        | `10000`                       |

Docker Compose sets `FRAUD_ANALYZER_URL` for `transactions` to
`http://app_fraud_analyzer:80`, the analyzer's address on the Compose network.

## Contracts

The JSON Schemas for the calls between `transactions` and `fraud-analyzer` live
in `contracts/fraud-analyzer/`: `analysis-request.schema.json` and
`analysis-response.schema.json`. Both services check their side against them in
`tests/contract/`: `transactions` checks the request it sends and the responses
it reads, and `fraud-analyzer` checks the requests it accepts and the responses
it returns.

## Tests

Every service has tests. The contract tests live in `tests/contract/` and are
run separately. To run one service, from its folder:

```sh
cd transactions
uv sync
uv run python -m pytest
```

Lint and format each service with [Ruff](https://docs.astral.sh/ruff/), run
from its folder: `uv run ruff check` and `uv run ruff format`.

The `transactions` tests use an in-memory SQLite database and a fake
fraud-analyzer transport, so they make no network calls.

To run the contract tests only: `uv run python -m pytest tests/contract`.

GitHub Actions (`.github/workflows/ci.yml`) runs these checks for every
service on pull requests and pushes to `main`: `uv sync --locked`, Ruff lint and
format check, pytest (without the contract tests), and `docker build`. A separate
`contracts` job runs the contract tests for `transactions` and `fraud-analyzer`.

## License

[Apache License 2.0](LICENSE)
