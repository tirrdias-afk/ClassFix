-- =====================================================================
--  Миграция: «корпус → қабат → кабинет» құрылымына көшу (2026-12-03)
--  Ескі базаға бір рет орындалады, сосын seed.sql іске қосылады.
--  Ескі мысал ғимараттар («Бас ғимарат», «№2 корпус») мен олардың
--  аудиториялары өшіріледі (оларда өтінім мен зат болмауы керек).
-- =====================================================================

CREATE TABLE IF NOT EXISTS floors (
    id           SERIAL PRIMARY KEY,
    building_id  INTEGER  NOT NULL REFERENCES buildings (id) ON DELETE CASCADE,
    number       SMALLINT NOT NULL CHECK (number BETWEEN -5 AND 100),
    UNIQUE (building_id, number)
);

-- Ескі мысал ғимараттар мен олардың аудиториялары
DELETE FROM rooms WHERE building_id IN (SELECT id FROM buildings WHERE name IN ('Бас ғимарат', '№2 корпус'));
DELETE FROM buildings WHERE name IN ('Бас ғимарат', '№2 корпус');

-- rooms: floor (сан) → floor_id (floors кестесіне сілтеме)
ALTER TABLE rooms DROP COLUMN IF EXISTS floor;
ALTER TABLE rooms ADD COLUMN IF NOT EXISTS floor_id INTEGER REFERENCES floors (id) ON DELETE RESTRICT;
ALTER TABLE rooms ALTER COLUMN floor_id SET NOT NULL;   -- басқа аудитория қалса, осы жерде тоқтайды
CREATE INDEX IF NOT EXISTS ix_rooms_floor ON rooms (floor_id);
