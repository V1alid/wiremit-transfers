# Wiremit Transfers Service (v1)

A small API for sending USD to saved recipients. Fee: 3% of the amount, minimum USD 2.00. Amounts must be between USD 10 and USD 1,000.

**Stack:** Python 3.12 · FastAPI · PostgreSQL 16 · psycopg 3 · pytest · Docker Compose · GitHub Actions

```
app/fees.py        Task 2: fixed fee calculation
app/main.py        Task 3: API endpoints
app/db.py          DB settings from environment variables
db/schema.sql      Task 1: tables and constraints
db/seed.sql        Task 1: sample data
db/queries.sql     Task 1: the three report queries
tests/             unit tests (fees) and API tests
Dockerfile, docker-compose.yml, .env.example, .github/workflows/ci.yml   Task 4
```

## Start the service

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/).

```bash
cp .env.example .env          # Windows PowerShell: copy .env.example .env
docker compose up --build
```

Compose starts Postgres, loads `schema.sql` and `seed.sql` on first run, waits until the DB is healthy, then starts the API on http://localhost:8000. Interactive docs are at http://localhost:8000/docs.

To start again from an empty database: `docker compose down -v`, then `docker compose up --build`.

## Try it

These are bash commands. On Windows, the easiest way is the "Try it out" buttons at http://localhost:8000/docs. PowerShell 5.1 strips the quotes from JSON passed to `curl.exe`.

```bash
curl http://localhost:8000/health

# Create a transfer: 201, fee 3.00, total 103.00
curl -X POST http://localhost:8000/transfers -H "Content-Type: application/json" \
     -d '{"customerId": 1, "recipientId": 1, "amount": "100.00"}'

# Invalid amount: 400 "amount: Input should be greater than or equal to 10"
curl -X POST http://localhost:8000/transfers -H "Content-Type: application/json" \
     -d '{"customerId": 1, "recipientId": 1, "amount": 5}'

# Recipient belongs to another customer: 400
curl -X POST http://localhost:8000/transfers -H "Content-Type: application/json" \
     -d '{"customerId": 1, "recipientId": 3, "amount": 50}'

curl http://localhost:8000/transfers/1
curl -X PATCH http://localhost:8000/transfers/1/cancel     # 200, then 409 if repeated
curl "http://localhost:8000/customers/1/transfers?status=PAID"
```

Run the three report queries:

```bash
docker compose exec db sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /queries/queries.sql'
```

## Run the tests

The fee unit tests need nothing. The API tests need the database running, so start it with `docker compose up -d db`, then:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
pytest -v
```

Host, port, DB name and user default to the values in `.env.example`. The password has no default, so set it to the value in your `.env` first: `export DB_PASSWORD=...` (PowerShell: `$env:DB_PASSWORD="..."`). The API tests only add rows and never delete any, so they are safe to run against the dev database.

CI (`.github/workflows/ci.yml`) runs on every push and pull request:
1. **test**: starts a Postgres service container, loads the schema and seed data, checks that `queries.sql` runs, then runs `pytest`.
2. **docker**: builds the image, runs `docker compose up --wait` (which waits for both healthchecks), then calls `/health` and creates a real transfer through the running stack.

## Where I focused, and why: DevOps

I'm most interested in how services are built, shipped and kept running, so after getting every task working I spent the extra time making the setup reliable:

- **One command, and it starts in the right order.** The DB healthcheck uses `pg_isready -h 127.0.0.1`. During its first-run setup Postgres only listens on a local socket, so the DB stays "unhealthy" until the schema and seed data have fully loaded, and the API never starts against a half-built database.
- **Meaningful healthchecks.** `/health` runs `SELECT 1` and returns 503 if the DB can't be reached. The Docker `HEALTHCHECK` calls it, so "healthy" means the service can actually do work, not just that the process is up.
- **CI tests the thing we ship.** Besides the unit and API tests on real Postgres, a second job builds the Docker image and does an end-to-end call through Compose. That catches problems in the Dockerfile and Compose file that unit tests can't see.
- **Safe defaults.** The container runs as a non-root user, the DB port is published on localhost only, `.env` is git-ignored, Compose refuses to start without a `.env`, the image only contains the app code, and dependencies are pinned and cached in their own layer.

## Decisions

- **Money is never a float.** It's `NUMERIC(12,2)` in Postgres, `Decimal` in Python, and a string in JSON responses (`"103.00"`), so no cent is lost to binary rounding. Requests can send the amount as a number or a string.
- **The database enforces the rules too, not just the API.** CHECK constraints cover the status values, the amount range, the minimum fee and `total = amount + fee`. A composite foreign key `(recipient_id, customer_id) → recipients(id, customer_id)` makes it impossible to store a transfer to a recipient who belongs to someone else, even if a future bug skips the API check.
- **Cancelling is race-safe.** It's a single `UPDATE ... WHERE status = 'PENDING' RETURNING`. If two cancel requests, or a cancel and a payout, arrive at the same moment, only one can win. The other gets a 409.

## Task 2: what was wrong with `calculate_fee`

1. `amount * 0.3` charges 30%, not 3%.
2. `fee == 2` is a comparison, not an assignment, so the minimum fee was never applied.
3. `round(fee)` rounds to whole dollars, and Python's `round` uses banker's rounding. Fees need cents.
4. Floats can't represent cents exactly. The fix uses `Decimal`, rounding half-up to the cent.

## Assumptions

- A customer or recipient that doesn't exist in the POST body is **invalid input, so 400** (as the brief says). An unknown id in the URL path returns **404**.
- Amounts may have at most 2 decimal places, so `10.001` is rejected.
- Query (b) "this month" means the current calendar month in the database's timezone (UTC). It **excludes FAILED and CANCELLED** transfers, because no money moved.
- Validation errors return 400 instead of FastAPI's default 422, with a message such as `amount: Input should be ...`.
- Seed dates are relative to `now()`, so the queries always return results whenever the DB is created.
- Authentication is out of scope for v1.

## Not done / what I'd do next

- **Idempotency keys on `POST /transfers`**, so a client retrying after a timeout can't send money twice. This is the most important gap for a payments API.
- Authentication, so customers can only see and act on their own transfers.
- A connection pool (`psycopg_pool`) instead of one connection per request.
- A migrations tool (e.g. Alembic) instead of init scripts that only run on an empty volume.
- Payout status changes (PENDING → PAID/FAILED), with an audit log of every status change.
- A separate test database that is reset for each run, so tests can also check exact counts.
- CI: lint (ruff), an image vulnerability scan (Trivy), and pushing tagged images to a registry.
- Structured logs and request metrics.
