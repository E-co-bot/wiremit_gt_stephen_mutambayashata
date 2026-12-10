-- =====================================================================
-- Wiremit transfers service: database schema (PostgreSQL 16)
--
-- Design notes
--   * Money is NUMERIC(12, 2): exact decimal arithmetic, never float.
--   * Every amount is in USD, so there is no currency column yet.
--   * Timestamps are TIMESTAMPTZ (stored in UTC, time-zone aware).
--   * Rules that must never be broken (amount range, allowed statuses,
--     total = amount + fee, recipient belongs to customer) are enforced
--     here as constraints, so bad data is rejected even if a bug in the
--     API (or a manual SQL statement) tries to write it.
-- =====================================================================

-- Drop in reverse dependency order so the script can be re-run safely.
DROP TABLE IF EXISTS transfers;
DROP TABLE IF EXISTS recipients;
DROP TABLE IF EXISTS customers;

-- ---------------------------------------------------------------------
-- customers: people who send money with Wiremit
-- ---------------------------------------------------------------------
CREATE TABLE customers (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT        NOT NULL CHECK (length(trim(full_name)) > 0),
    email       TEXT        NOT NULL UNIQUE,
    phone       TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------------
-- recipients: people a customer has saved; each belongs to ONE customer
-- ---------------------------------------------------------------------
CREATE TABLE recipients (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT      NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    full_name    TEXT        NOT NULL CHECK (length(trim(full_name)) > 0),
    phone        TEXT,
    country      CHAR(2)     NOT NULL DEFAULT 'ZW',  -- ISO 3166-1 alpha-2 code
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),

    -- id is already unique on its own; this extra unique pair exists only
    -- so that transfers can point at (recipient, customer) together below.
    UNIQUE (id, customer_id)
);

-- Look up "all recipients of customer X" quickly.
CREATE INDEX idx_recipients_customer_id ON recipients (customer_id);

-- ---------------------------------------------------------------------
-- transfers: money sent from a customer to one of their recipients
-- ---------------------------------------------------------------------
CREATE TABLE transfers (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id   BIGINT        NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    recipient_id  BIGINT        NOT NULL,
    amount        NUMERIC(12,2) NOT NULL CHECK (amount BETWEEN 10.00 AND 1000.00),
    fee           NUMERIC(12,2) NOT NULL CHECK (fee >= 2.00),
    total         NUMERIC(12,2) NOT NULL,
    status        TEXT          NOT NULL DEFAULT 'PENDING'
                  CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ   NOT NULL DEFAULT now(),

    -- The customer always pays the amount plus the fee.
    CONSTRAINT transfers_total_is_amount_plus_fee CHECK (total = amount + fee),

    -- Composite foreign key: the recipient must exist AND belong to the
    -- same customer who is sending. The database itself makes it
    -- impossible to send money to another customer's recipient.
    CONSTRAINT transfers_recipient_belongs_to_customer
        FOREIGN KEY (recipient_id, customer_id)
        REFERENCES recipients (id, customer_id) ON DELETE RESTRICT
);

-- "A customer's transfers, newest first" (GET /customers/{id}/transfers).
CREATE INDEX idx_transfers_customer_created ON transfers (customer_id, created_at DESC);

-- Partial index: only PENDING rows, which is what the "stuck transfers"
-- query scans. It stays small because most transfers end up PAID.
CREATE INDEX idx_transfers_pending_created ON transfers (created_at) WHERE status = 'PENDING';

-- The composite foreign key above already gets an index via the UNIQUE
-- pair on recipients; this one helps "all transfers to recipient X".
CREATE INDEX idx_transfers_recipient_id ON transfers (recipient_id);
