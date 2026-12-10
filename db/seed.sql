-- =====================================================================
-- Sample data (fictional people with Shona names; no real customer data)
--
-- Run after schema.sql on an empty database: rows get ids 1, 2, 3...
-- in the order they are inserted, and the transfers below rely on that.
--
-- Dates are written relative to now() so the queries in queries.sql
-- always have something to show, whenever the seed is loaded:
--   * "now() - interval 'N hours'"            -> earlier today / this month
--   * "date_trunc('month', now()) - ..."     -> last month
-- (Edge case: in the first few hours of a month, some "hours ago" rows
--  fall into the previous month. Acceptable for sample data.)
--
-- Every fee follows the rule: 3% of the amount, minimum 2.00, rounded to
-- cents; total = amount + fee (the schema rejects anything else).
-- =====================================================================

-- Customers: ids 1-4. Nyasha (4) has never sent a transfer.
INSERT INTO customers (full_name, email, phone) VALUES
    ('Tendai Moyo',     'tendai.moyo@example.com',     '+263771000001'),  -- 1
    ('Rudo Chikomo',    'rudo.chikomo@example.com',    '+263771000002'),  -- 2
    ('Tatenda Mapfumo', 'tatenda.mapfumo@example.com', '+263771000003'),  -- 3
    ('Nyasha Mutasa',   'nyasha.mutasa@example.com',   '+263771000004');  -- 4

-- Recipients: ids 1-5, each saved by one customer.
INSERT INTO recipients (customer_id, full_name, phone, country) VALUES
    (1, 'Farai Moyo',      '+263772000001', 'ZW'),  -- 1 (Tendai's)
    (1, 'Chipo Moyo',      '+263772000002', 'ZW'),  -- 2 (Tendai's)
    (2, 'Tapiwa Chikomo',  '+263772000003', 'ZW'),  -- 3 (Rudo's)
    (3, 'Rufaro Mapfumo',  '+263772000004', 'ZW'),  -- 4 (Tatenda's)
    (4, 'Kudzai Mutasa',   '+263772000005', 'ZW');  -- 5 (Nyasha's, never used)

-- Transfers: 12 rows, mixed statuses and dates.
INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    -- Tendai Moyo
    (1, 1,  100.00,  3.00,  103.00, 'PAID',      now() - interval '5 hours'),
    (1, 2,  250.00,  7.50,  257.50, 'PAID',      now() - interval '4 hours'),
    (1, 1,   50.00,  2.00,   52.00, 'PENDING',   now() - interval '3 hours'),   -- stuck > 1h
    (1, 2, 1000.00, 30.00, 1030.00, 'PAID',      date_trunc('month', now()) - interval '10 days'),
    -- Rudo Chikomo
    (2, 3,   66.67,  2.00,   68.67, 'PENDING',   now() - interval '2 hours'),   -- stuck > 1h
    (2, 3,  500.00, 15.00,  515.00, 'FAILED',    now() - interval '6 hours'),
    (2, 3,   10.00,  2.00,   12.00, 'CANCELLED', now() - interval '7 hours'),
    (2, 3,  300.00,  9.00,  309.00, 'PAID',      date_trunc('month', now()) - interval '3 days'),
    -- Tatenda Mapfumo
    (3, 4,  750.00, 22.50,  772.50, 'PAID',      now() - interval '8 hours'),
    (3, 4,  120.00,  3.60,  123.60, 'PENDING',   now() - interval '20 minutes'), -- recent, not stuck
    (3, 4,   45.50,  2.00,   47.50, 'FAILED',    now() - interval '10 hours'),
    (3, 4,  999.99, 30.00, 1029.99, 'PENDING',   date_trunc('month', now()) - interval '20 days'); -- stuck since last month

-- Sample rows were never updated after creation, so make updated_at match.
UPDATE transfers SET updated_at = created_at;
