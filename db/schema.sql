-- Wiremit transfers service: schema (PostgreSQL 16)

CREATE TABLE customers (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT        NOT NULL CHECK (length(trim(full_name)) > 0),
    email       TEXT        NOT NULL UNIQUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE recipients (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT      NOT NULL REFERENCES customers (id),
    full_name    TEXT        NOT NULL CHECK (length(trim(full_name)) > 0),
    phone        TEXT        NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Target for the composite FK below, so the DB itself enforces
    -- "the recipient belongs to the customer who sends the transfer".
    UNIQUE (id, customer_id)
);

CREATE INDEX recipients_customer_id_idx ON recipients (customer_id);

CREATE TABLE transfers (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id   BIGINT        NOT NULL REFERENCES customers (id),
    recipient_id  BIGINT        NOT NULL,
    -- NUMERIC, never FLOAT, for money: exact cents, no binary rounding errors.
    amount        NUMERIC(12,2) NOT NULL CHECK (amount BETWEEN 10 AND 1000),
    fee           NUMERIC(12,2) NOT NULL CHECK (fee >= 2),
    total         NUMERIC(12,2) NOT NULL,
    status        TEXT          NOT NULL DEFAULT 'PENDING'
                  CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CHECK (total = amount + fee),
    FOREIGN KEY (recipient_id, customer_id) REFERENCES recipients (id, customer_id)
);

-- GET /customers/{id}/transfers (newest first) and query (b).
CREATE INDEX transfers_customer_created_idx ON transfers (customer_id, created_at DESC);
-- Query (a): only PENDING rows are indexed, so it stays small.
CREATE INDEX transfers_pending_created_idx ON transfers (created_at) WHERE status = 'PENDING';
