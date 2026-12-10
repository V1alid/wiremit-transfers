-- Sample data (fictional people). Dates are relative to now() so the
-- queries in queries.sql always return rows, whenever the DB is created.

INSERT INTO customers (full_name, email) VALUES
    ('Tendai Moyo',     'tendai.moyo@example.com'),      -- 1
    ('Rudo Chikwanha',  'rudo.chikwanha@example.com'),   -- 2
    ('Farai Ncube',     'farai.ncube@example.com'),      -- 3
    ('Nyasha Dube',     'nyasha.dube@example.com');      -- 4: never sends

INSERT INTO recipients (customer_id, full_name, phone) VALUES
    (1, 'Tatenda Moyo',      '+263771000001'),   -- 1
    (1, 'Chipo Moyo',        '+263771000002'),   -- 2
    (2, 'Kudakwashe Chikwanha', '+263772000003'),-- 3
    (3, 'Blessing Ncube',    '+263773000004'),   -- 4
    (4, 'Simbarashe Dube',   '+263774000005');   -- 5

-- fee = max(3% of amount rounded half-up to the cent, 2.00); total = amount + fee
INSERT INTO transfers (customer_id, recipient_id, amount, fee, total, status, created_at) VALUES
    (1, 1,  100.00,  3.00,  103.00, 'PENDING',   now() - interval '3 hours'),
    (1, 2,   50.00,  2.00,   52.00, 'PAID',      now() - interval '2 days'),
    (1, 1,  250.00,  7.50,  257.50, 'PAID',      now() - interval '10 days'),
    (1, 2,   75.50,  2.27,   77.77, 'PAID',      now() - interval '40 days'),
    (2, 3, 1000.00, 30.00, 1030.00, 'PAID',      now() - interval '1 day'),
    (2, 3,   66.67,  2.00,   68.67, 'FAILED',    now() - interval '5 days'),
    (2, 3,  400.00, 12.00,  412.00, 'PENDING',   now() - interval '30 minutes'),
    (2, 3,  120.00,  3.60,  123.60, 'PENDING',   now() - interval '90 days'),
    (3, 4,   10.00,  2.00,   12.00, 'CANCELLED', now() - interval '3 days'),
    (3, 4,  150.00,  4.50,  154.50, 'PENDING',   now() - interval '26 hours'),
    (3, 4,  500.00, 15.00,  515.00, 'PAID',      now() - interval '2 hours');
