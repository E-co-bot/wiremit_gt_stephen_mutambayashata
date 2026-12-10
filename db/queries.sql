-- =====================================================================
-- Reporting queries for the Wiremit transfers service (PostgreSQL)
-- =====================================================================


-- ---------------------------------------------------------------------
-- (a) PENDING transfers older than 1 hour, with customer and recipient
--     names. These are "stuck" transfers someone should look at.
--     Oldest first, so the most urgent is at the top.
--     The partial index idx_transfers_pending_created serves the WHERE.
-- ---------------------------------------------------------------------
SELECT
    t.id                         AS transfer_id,
    c.full_name                  AS customer_name,
    r.full_name                  AS recipient_name,
    t.amount,
    t.fee,
    t.total,
    t.created_at,
    now() - t.created_at         AS pending_for
FROM transfers  t
JOIN customers  c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < now() - interval '1 hour'
ORDER BY t.created_at ASC;


-- ---------------------------------------------------------------------
-- (b) Total amount and total fees per customer for THIS calendar month,
--     highest total amount first.
--
--     Assumption: only PAID transfers count. FAILED and CANCELLED ones
--     moved no money, and PENDING ones have not been collected yet. To
--     include PENDING too, change the filter to
--     status IN ('PAID', 'PENDING').
--
--     The date filter is a half-open range [start of month, start of
--     next month), which is exact and lets PostgreSQL use an index on
--     created_at (wrapping the column in a function would not).
-- ---------------------------------------------------------------------
SELECT
    c.id               AS customer_id,
    c.full_name        AS customer_name,
    COUNT(*)           AS transfer_count,
    SUM(t.amount)      AS total_amount,
    SUM(t.fee)         AS total_fees
FROM transfers t
JOIN customers c ON c.id = t.customer_id
WHERE t.status = 'PAID'
  AND t.created_at >= date_trunc('month', now())
  AND t.created_at <  date_trunc('month', now()) + interval '1 month'
GROUP BY c.id, c.full_name
ORDER BY total_amount DESC, c.full_name;   -- name breaks ties predictably


-- ---------------------------------------------------------------------
-- (c) Customers who have never sent a transfer (of any status).
--     NOT EXISTS is clear about intent and, unlike NOT IN, behaves
--     correctly even if the subquery could return NULLs.
-- ---------------------------------------------------------------------
SELECT
    c.id,
    c.full_name,
    c.email,
    c.created_at
FROM customers c
WHERE NOT EXISTS (
    SELECT 1
    FROM transfers t
    WHERE t.customer_id = c.id
)
ORDER BY c.full_name;
