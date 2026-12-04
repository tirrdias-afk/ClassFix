-- =====================================================================
--  Миграция: жұмысшылар (шеберлер) және өтінімге жұмысшы тағайындау (2026-12-03)
--  Ескі базаға бір рет орындалады, сосын schema.sql (көріністер) және seed.sql.
-- =====================================================================
CREATE TABLE IF NOT EXISTS workers (
    id           SERIAL PRIMARY KEY,
    full_name    VARCHAR(100) NOT NULL UNIQUE,
    specialty    VARCHAR(50)  NOT NULL,
    category_id  INTEGER      REFERENCES categories (id) ON DELETE SET NULL,
    phone        VARCHAR(20),
    is_active    BOOLEAN      NOT NULL DEFAULT TRUE
);
ALTER TABLE issues ADD COLUMN IF NOT EXISTS worker_id INTEGER REFERENCES workers (id) ON DELETE SET NULL;
-- v_issues_full көрінісіне жаңа бағандар қосылады (schema.sql қайта жасайды)
DROP VIEW IF EXISTS v_issues_full;
