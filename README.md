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
`fraud-analyzer` whether to approve it over HTTP, records the answer, and
publishes an event to RabbitMQ once the transaction is final. `fraud-analyzer`
applies a simple amount rule. `notifications` consumes the events and logs the
notification it would send. It sends nothing yet.

## Services

| Service          | Port | Current behavior                                            |
| ---------------- | ---- | ----------------------------------------------------------- |
| `transactions`   | 8081 | Creates transactions, asks `fraud-analyzer`, publishes events |
| `fraud-analyzer` | 8082 | Analyses a transaction and answers approved or discarded    |
| `notifications`  | 8083 | Consumes transaction events and logs the notification it would send |
| `rabbitmq`       | 5672, 15672 | Message broker; the management UI is on 15672        |

Every service exposes `GET /` and `GET /version`.

## Flow

1. A client calls `POST /transactions` on `transactions`.
2. `transactions` stores the transaction with status `in_progress`.
3. `transactions` calls `POST /analyses` on `fraud-analyzer` with a 2 second
   timeout.
4. `fraud-analyzer` answers `discarded` when the amount is above the limit,
   otherwise `approved`. It stores and publishes nothing.
5. `transactions` saves that status and returns `201` with the final status.
6. If the status is `approved` or `discarded`, `transactions` publishes an event
   after the response is sent. Nothing is published while the status is
   `in_progress`.

If `fraud-analyzer` is unreachable, times out, returns an error, or returns an
invalid body, `transactions` logs a warning, keeps the status `in_progress`, and
still returns `201`.

If RabbitMQ is down, the service still starts and the POST still returns `201`.
The publish failure is logged and the event is lost.

7. `notifications` consumes each event from its queue, `notifications.transactions`.
   It logs the channel it would use (`email`, `push` or `sms`), skips events it
   has already seen, and rejects events it cannot read (see below).

## Running

Each service is a separate [uv](https://docs.astral.sh/uv/) project pinned to
Python 3.14 (see `.python-version`) and locked in its own `uv.lock`. Docker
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

`origin` is required: `"app"`, `"web"` or `"internal"`. A missing or different
value gets a `422`.

`amount` is an integer. The response adds the transaction `id` and its `status`.

`notification_type` is optional: `"email"`, `"push"` or `"sms"`, defaulting to
`"push"`. Any other value gets a `422`. It is not stored and not in the
response. It only goes into the published event.

`POST /analyses` on the `fraud-analyzer` service takes the transaction
`transaction_id` and `amount`, and answers:

```json
{ "transaction_id": 1, "status": "approved" }
```

Unknown fields in either request are ignored, so `transactions` may also send
`customer_id` and `origin`, which `fraud-analyzer` does not use. A missing
`transaction_id` or `amount` gets a `422`.

Transactions are stored in SQLite at `resources/transactions.db`, inside the
service folder. The folder and the table are created when the service starts.

### Events

`transactions` publishes to the durable topic exchange `transactions`, with
persistent messages, using the routing keys `transaction.approved` and
`transaction.discarded`. The body is JSON:

```json
{
  "event_id": "5c6af064-3cc1-4386-b3ea-50cec76b50a1",
  "occurred_at": "2026-12-29T04:16:56.796733Z",
  "transaction_id": 1,
  "customer_id": "a80fdc63-d71f-4a4e-a697-f607b940c0ae",
  "amount": 42,
  "status": "approved",
  "notification_type": "push"
}
```

**Messages are dropped until a consumer declares and binds a queue.** Publishing
does not fail when no queue is bound. `notifications` declares and binds its
queue, so events are kept once it is running.

The AsyncAPI document lists both channels and the event schema. To get it from
code, run from the `transactions` folder:

```sh
uv run python -c "import json; from src.main import app; print(json.dumps(app.schema.to_specification().to_jsonable(), indent=2))"
```

## Configuration

Settings are read from environment variables.

| Service          | Variable              | Default                       |
| ---------------- | --------------------- | ----------------------------- |
| `transactions`   | `DATABASE_URL`        | `sqlite:///resources/transactions.db` |
| `transactions`   | `FRAUD_ANALYZER_URL`  | `http://localhost:8082`       |
| `transactions`   | `FRAUD_ANALYZER_TIMEOUT` | `2.0` seconds              |
| `transactions`   | `RABBITMQ_URL`        | `amqp://guest:guest@localhost:5672/` |
| `transactions`   | `PUBLISH_TIMEOUT`     | `2.0` seconds                 |
| `fraud-analyzer` | `AMOUNT_LIMIT`        | `10000`                       |
| `notifications`  | `RABBITMQ_URL`        | `amqp://guest:guest@localhost:5672/` |
| `notifications`  | `SEEN_EVENTS_LIMIT`   | `10000` event ids             |

Docker Compose sets `FRAUD_ANALYZER_URL` for `transactions` to
`http://app_fraud_analyzer:80`, the analyzer's address on the Compose network.
Compose sets `RABBITMQ_URL` to `rabbitmq` for `transactions` and `notifications`,
and both wait for RabbitMQ to be healthy before starting.

### Notifications

`notifications` declares the durable queue `notifications.transactions`, bound to
the `transactions` exchange with the routing key `transaction.*`. It reads only
the fields it uses (`event_id`, `transaction_id`, `status`, `notification_type`)
and ignores the rest. For each event it logs one line, for example
`Would send a push notification for transaction 1 (approved)`. It sends nothing.

- **Duplicates:** the most recent `SEEN_EVENTS_LIMIT` event ids are remembered in
  memory, and a repeated `event_id` is logged and skipped. **This memory does
  not survive a restart.** After a restart, an event redelivered by RabbitMQ is
  handled again.
- **Dead letters:** a message that cannot be read, such as invalid JSON, a
  missing field, or an unknown status or notification type, is rejected without
  requeue. RabbitMQ then moves it to the dead-letter exchange `notifications.dlx`,
  which delivers it to the queue `notifications.transactions.dlq`. That queue has
  no consumer, so the messages stay there for inspection.
- **Broker down:** the service starts and serves HTTP while RabbitMQ is down. It
  connects in the background, declares its queues, and starts consuming when
  RabbitMQ is reachable.

## Contracts

The contract between `transactions` (consumer) and `fraud-analyzer` (provider)
is tolerant: each side ignores fields it does not use. Nothing is committed as a
schema file. The checks live in `libs/contract-testing/`, a shared library
(package `contract_testing`) with no knowledge of any one service. It generates
the provider's OpenAPI document at test time by running the provider's
`src.main:app` with `uv run` in its folder, and checks:

- the request the consumer sends is accepted by the provider's schema;
- the response model's required fields are required by the provider too, with
  compatible types and formats, and any status values the provider can send are
  ones the consumer knows;
- anything the checker does not recognise, such as `anyOf` or nullable types,
  counts as a problem.

Extra fields in a response are fine. An unknown status keeps the transaction
in_progress. The fraud pair's tests are in `transactions/tests/contract/`.

The same library checks the events that `transactions` publishes against what
`notifications` reads. It generates the provider's AsyncAPI document with
`app.schema.to_specification().to_jsonable()`, finds the single message on the
channel (`transaction.approved` or `transaction.discarded`), and applies the same
rules: the consumer's required fields must be required by the producer, with the
same type and format, and the producer's enum values must be a subset of the
consumer's. The pair's tests are in `notifications/tests/contract/`.

To add a contract test for a new consumer and provider pair:

1. In the consumer, add `jsonschema` to its dev dependencies and add
   `pythonpath = ["../libs/contract-testing"]` under `[tool.pytest.ini_options]`
   in its `pyproject.toml`.
2. Create `tests/contract/test_<provider>_contract.py`. For HTTP, use
   `request_problems` on the body the consumer sends and `response_problems`
   with the consumer's response model's `model_json_schema()`. For events, use
   `message_problems` with the channel name and the consumer's message model's
   `model_json_schema()`. Each takes the provider's folder, and each must
   return `[]`.
3. Add the consumer's `uv sync --locked` and `uv run python -m pytest
   tests/contract` steps to the `contracts` job in `.github/workflows/ci.yml`,
   and its `uv.lock` to the cache glob.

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

The `transactions` tests use an in-memory SQLite database, a fake
fraud-analyzer transport, and FastStream's in-memory RabbitMQ broker, so they
need no server and make no network calls. `notifications` tests use the same
in-memory broker.

To run the contract tests only, from `transactions`:
`uv run python -m pytest tests/contract`. They need `uv` on the PATH. The shared
library has its own tests, run from `libs/contract-testing` with
`uv run python -m pytest`.

GitHub Actions (`.github/workflows/ci.yml`) runs these checks for every
service on pull requests and pushes to `main`: `uv sync --locked`, Ruff lint and
format check, pytest (without the contract tests), and `docker build`. A separate
`contracts` job checks the shared library in `libs/contract-testing` (lint,
format, tests) and then runs `uv run python -m pytest tests/contract` in
`transactions`, `fraud-analyzer` and `notifications`. Those runs generate the
providers' documents.

## License

[Apache License 2.0](LICENSE)
