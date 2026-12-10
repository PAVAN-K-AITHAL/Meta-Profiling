-- Deterministic data: every fresh container holds exactly the same rows.
CREATE TABLE orders (id serial PRIMARY KEY, user_id int NOT NULL, amount numeric(10,2), status text);
INSERT INTO orders (user_id, amount, status)
SELECT (g::bigint * 7919) % 20000, (g % 50000) / 100.0, (ARRAY['pending','shipped','done'])[g % 3 + 1]
FROM generate_series(1, 400000) g;
CREATE INDEX ON orders (user_id);
VACUUM ANALYZE orders;
