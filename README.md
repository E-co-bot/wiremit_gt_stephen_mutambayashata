# Wiremit transfers service

First version of Wiremit's transfers service. Customers send USD to recipients they have saved. Wiremit charges 3% of the amount (minimum USD 2.00), the customer pays amount + fee, and amounts must be between USD 10 and USD 1,000.

**Stack:** Python 3.13, FastAPI, PostgreSQL 16 (via psycopg 3, plain SQL, no ORM), pytest, Docker, GitHub Actions.

## Quick start (Docker)

```bash
cp .env.example .env          # then set DB_PASSWORD to anything you like
docker compose up --build
```

This starts PostgreSQL, loads `db/schema.sql` and `db/seed.sql`, and starts the API on port 8000 once the database is healthy.

- **Web page:** <http://localhost:8000/> to create, view, filter and cancel transfers
- **Interactive API docs:** <http://localhost:8000/docs>

![The transfers web page](docs/web-page.png)

```bash
curl localhost:8000/health
curl -X POST localhost:8000/transfers -H 'Content-Type: application/json' \
     -d '{"customerId": 1, "recipientId": 1, "amount": 66.67}'
curl localhost:8000/transfers/1
curl -X PATCH localhost:8000/transfers/3/cancel
curl 'localhost:8000/customers/1/transfers?status=PAID'
```

The schema and sample data are only loaded the first time the database volume is created. To start again from clean sample data: `docker compose down -v && docker compose up --build`.

## Running the tests

The API tests use a real PostgreSQL database called `wiremit_test`, which they **wipe and reload before every test**. Never point `TEST_DB_NAME` at a database you care about.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

# Easiest: reuse the compose database (exposed on localhost:5432)
docker compose up -d db
docker compose exec db createdb -U wiremit wiremit_test

export DB_HOST=localhost DB_USER=wiremit DB_PASSWORD=<your password from .env>
pytest -v
```

The fee unit tests (`tests/test_fees.py`) need no database: `pytest tests/test_fees.py`.

CI (`.github/workflows/ci.yml`) runs on every push: it checks that `schema.sql`, `seed.sql` and `queries.sql` run cleanly, runs the whole test suite against a PostgreSQL service container, and starts the full `docker compose` stack to check that `/health` answers.

## Running the API without Docker

With a PostgreSQL you already have, load the schema and data, then start the server:

```bash
psql -d wiremit -f db/schema.sql -f db/seed.sql
export DB_HOST=localhost DB_NAME=wiremit DB_USER=wiremit DB_PASSWORD=...
uvicorn app.main:app --reload
```

## Project layout

```
db/schema.sql        Tables, constraints and indexes (Task 1)
db/seed.sql          Sample data: 4 customers, 5 recipients, 12 transfers
db/queries.sql       The three reporting queries (Task 1)
app/fees.py          The fixed fee calculation (Task 2)
app/main.py          FastAPI app: endpoints and error handling (Task 3)
app/static/          Web page: index.html, style.css, app.js (focus area)
app/schemas.py       Request/response models and input validation
app/repository.py    Every SQL statement the API runs
app/db.py            Connection pool
app/config.py        Settings from environment variables
tests/               Unit tests (fees), API tests and web-support tests (real database)
Dockerfile, docker-compose.yml, .env.example, .github/workflows/ci.yml   (Task 4)
```

## API

| Endpoint | Success | Errors |
|---|---|---|
| `GET /health` | 200 `{"status": "ok"}` | 503 `{"status": "error", ...}` if the database can't be reached |
| `POST /transfers` | 201 with the new PENDING transfer | 400 invalid input, unknown customer/recipient, or recipient of another customer |
| `GET /transfers/{id}` | 200 | 404 not found, 400 non-numeric id |
| `PATCH /transfers/{id}/cancel` | 200 with the cancelled transfer | 409 if not PENDING, 404 not found |
| `GET /customers/{id}/transfers[?status=]` | 200, newest first | 404 unknown customer, 400 unknown status |

Extra read-only endpoints used by the web page:

| Endpoint | Returns |
|---|---|
| `GET /customers` | All customers (id, name), alphabetical |
| `GET /customers/{id}/recipients` | That customer's saved recipients; 404 unknown customer |
| `GET /fees?amount=66.67` | Fee preview `{amount, fee, total}` without saving anything; 400 invalid amount |

Errors always look like `{"error": "message"}`; validation errors add a `details` list such as `[{"field": "amount", "message": "amount must be between 10.00 and 1000.00 USD"}]`.

A transfer looks like:

```json
{"id": 13, "customerId": 1, "recipientId": 1, "amount": "66.67", "fee": "2.00",
 "total": "68.67", "currency": "USD", "status": "PENDING",
 "createdAt": "2026-12-10T14:22:13Z", "updatedAt": "2026-12-10T14:22:13Z"}
```

## Assumptions

- **Money is exact.** Amounts are `NUMERIC(12,2)` in the database and `Decimal` in Python, never float. They are returned as strings (`"66.67"`) so clients don't turn them into floats by accident.
- **Amounts must be whole cents.** `10.001` is rejected rather than silently rounded. `amount` may be sent as a JSON number or a string.
- **Fee rounding** is to the nearest cent, with halves rounded up (`ROUND_HALF_UP`), and the minimum fee is applied after rounding. 10 and 1,000 are both allowed (inclusive range).
- **Unknown customer or recipient on POST is a 400**, as the brief groups these checks with "invalid input". On `GET /customers/{id}/transfers` an unknown customer is a 404, because it is a missing resource in the URL.
- **IDs must be real JSON integers.** `"1"` (a string) is rejected, as are unknown fields such as a typo like `ammount`.
- **"This month" in query (b)** is the current calendar month in the database's time zone (UTC by default), and only **PAID** transfers count, because failed, cancelled and pending ones haven't collected money. The comment in `queries.sql` shows how to include PENDING.
- **Sample dates are relative to `now()`**, so the reporting queries always have rows to show whenever the seed is loaded.
- **There is no authentication.** Any caller can act for any customer. This is fine for a first version on a private network, not for production.
- All sample people are fictional (Shona names, `example.com` emails). No real customer data or real passwords are committed; `.env` is git-ignored.

## Where I chose to focus, and why

**Web: a simple page that uses the API to create and view transfers.** <!-- TODO Stephen: replace this sentence with your own reason in 1-2 sentences --> I enjoy building the part people actually see and use, and a page makes it easy to show that the whole service works end to end.

The page is at `/` and is served by the same FastAPI app, so `docker compose up` starts everything. It is plain HTML, CSS and JavaScript (`app/static/`), with no framework and no build step, so there is nothing extra to install and every line is easy to follow. It lets you:

- pick a customer and one of their saved recipients, type an amount and **see the fee and total live** before sending;
- send the transfer and see the API's own error messages (e.g. amount out of range) right under the form;
- see the customer's transfers newest first, **filter by status**, and **cancel** PENDING ones;
- look up any transfer by id; a badge shows whether the API and database are healthy.

Decisions worth noting:

- **No money maths in the browser.** JavaScript numbers are floats, so the fee preview calls `GET /fees`, which uses the same `Decimal` code as `POST /transfers`. The amount is sent to the API as a string.
- **Safe rendering.** Names from the database are inserted with `textContent`, never `innerHTML`, so they can't inject HTML or scripts.
- **Small UX details:** the fee preview waits 300 ms after typing stops (one request, not one per key), the Send button is disabled while a request is in flight (no double submits), and the layout stacks on phone screens.
- To support the page I added three small read-only endpoints (customers, recipients, fee quote), with tests.

The other tasks are done to a working level and beyond: the schema enforces the business rules with constraints, the API validates every input (68 automated tests against a real PostgreSQL database), and Docker/CI start the whole stack with one command and run the tests on every push.

## Not finished / what I would do next

Everything in the brief is done. With more time I would add:

1. **Authentication**, so a customer can only see and create their own transfers.
2. **Idempotency keys** on `POST /transfers`, so a retried request (e.g. after a network timeout) can't create a duplicate transfer and charge the customer twice.
3. **Pagination** on `GET /customers/{id}/transfers` (`limit` + cursor), as the list grows forever.
4. **Database migrations** (e.g. Alembic) instead of a single `schema.sql`, so the schema can change without losing data.
5. **A transfer status history table** (who changed what, when) for auditing, plus endpoints or a worker for the PENDING → PAID/FAILED transitions.
6. **Structured logging and metrics** (request ids, latency, count of stuck PENDING transfers from query (a)).
7. A linter/formatter (ruff) in CI.
8. **Browser tests** for the web page (e.g. Playwright) in CI, and a proper Wiremit logo (drop it at `app/static/logo.svg` and the header shows it).
