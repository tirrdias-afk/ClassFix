-- =====================================================================
--  ClassFix — PostgreSQL деректер базасының схемасы
--  Университет аудиториясындағы сынған заттарды хабарлау және бақылау
--
--  Іске қосу:  psql -U postgres -d classfix -f schema.sql
--  (немесе backend\init_db.py автоматты түрде орындайды)
--
--  Скрипт қайта іске қосылса да қауіпсіз (IF NOT EXISTS).
-- =====================================================================


-- ---------------------------------------------------------------------
-- 1. ПАЙДАЛАНУШЫЛАР
--    admin   — әкімші (десктоп)
--    teacher — мұғалім (десктоп)
--    student — студент (мобильді қосымша)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
    id             SERIAL PRIMARY KEY,
    full_name      VARCHAR(100) NOT NULL,
    email          VARCHAR(255) NOT NULL UNIQUE,
    password_hash  VARCHAR(255) NOT NULL,              -- bcrypt хэші, құпиясөздің өзі емес
    role           VARCHAR(20)  NOT NULL DEFAULT 'student'
                   CHECK (role IN ('admin', 'teacher', 'student')),
    phone          VARCHAR(20),
    department     VARCHAR(100),                       -- кафедра / факультет
    is_active      BOOLEAN      NOT NULL DEFAULT TRUE, -- бұғатталған аккаунт = FALSE
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_users_email ON users (email);


-- ---------------------------------------------------------------------
-- 2. ҚҰПИЯСӨЗДІ ҚАЛПЫНА КЕЛТІРУ КОДТАРЫ («Құпиясөзді ұмыттыңыз ба?»)
--    Код email-ге жіберіледі, базада тек хэші сақталады.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS password_reset_codes (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER     NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    code_hash   VARCHAR(255) NOT NULL,
    expires_at  TIMESTAMPTZ NOT NULL,                  -- мысалы, 10 минуттан кейін
    attempts    SMALLINT    NOT NULL DEFAULT 0,        -- қате енгізу саны
    is_used     BOOLEAN     NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_reset_user ON password_reset_codes (user_id);


-- ---------------------------------------------------------------------
-- 3. КОРПУСТАР → ҚАБАТТАР → КАБИНЕТТЕР (аудиториялар)
--    Иерархия: основной БД → 1..7-корпус → қабаттар → кабинеттер.
--    Кабинет нөмірі қабатқа байланысты: қабат·100 + реттік нөмір
--    (мысалы, 5-қабаттағы 1-кабинет — «501»).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS buildings (
    id       SERIAL PRIMARY KEY,
    name     VARCHAR(100) NOT NULL UNIQUE,             -- мысалы: «1-корпус», «7-корпус»
    address  VARCHAR(255)
);

CREATE TABLE IF NOT EXISTS floors (
    id           SERIAL PRIMARY KEY,
    building_id  INTEGER  NOT NULL REFERENCES buildings (id) ON DELETE CASCADE,
    number       SMALLINT NOT NULL CHECK (number BETWEEN -5 AND 100),  -- қабат нөмірі
    UNIQUE (building_id, number)
);

CREATE TABLE IF NOT EXISTS rooms (
    id           SERIAL PRIMARY KEY,
    building_id  INTEGER     NOT NULL REFERENCES buildings (id) ON DELETE RESTRICT,
    floor_id     INTEGER     NOT NULL REFERENCES floors (id) ON DELETE RESTRICT,
    number       VARCHAR(20) NOT NULL,                 -- кабинет нөмірі: «101», «1208»
    room_type    VARCHAR(30) NOT NULL DEFAULT 'lecture'
                 CHECK (room_type IN ('lecture', 'computer', 'laboratory', 'seminar', 'other')),
    capacity     SMALLINT CHECK (capacity IS NULL OR capacity > 0),
    UNIQUE (building_id, number)
);
CREATE INDEX IF NOT EXISTS ix_rooms_floor ON rooms (floor_id);


-- ---------------------------------------------------------------------
-- 4. ЗАТ САНАТТАРЫ (жиһаз, электроника, сантехника...)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS categories (
    id           SERIAL PRIMARY KEY,
    name         VARCHAR(50) NOT NULL UNIQUE,
    description  VARCHAR(255)
);


-- ---------------------------------------------------------------------
-- 4а. ЖҰМЫСШЫЛАР (шеберлер) — бұзылған техниканы жөндеуге шақырылады.
--     Әр жұмысшының мамандығы бір санатқа сәйкес: электрик → «Электр»,
--     сантехник → «Сантехника», IT-маман → «Электроника» т.б.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS workers (
    id           SERIAL PRIMARY KEY,
    full_name    VARCHAR(100) NOT NULL UNIQUE,
    specialty    VARCHAR(50)  NOT NULL,                 -- «Электрик», «Сантехник»...
    category_id  INTEGER      REFERENCES categories (id) ON DELETE SET NULL,
    phone        VARCHAR(20),
    is_active    BOOLEAN      NOT NULL DEFAULT TRUE
);


-- ---------------------------------------------------------------------
-- 5. АУДИТОРИЯДАҒЫ ЗАТТАР (инвентарь)
--    Сатып алу бағасы мен күні — шешім қабылдау (жөндеу ме, ауыстыру ма?)
--    және ЖИ болжамы (қай зат жиі сынады) үшін керек.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS items (
    id                SERIAL PRIMARY KEY,
    room_id           INTEGER      NOT NULL REFERENCES rooms (id) ON DELETE CASCADE,
    category_id       INTEGER      NOT NULL REFERENCES categories (id) ON DELETE RESTRICT,
    name              VARCHAR(100) NOT NULL,           -- «Проектор Epson», «Парта», «Розетка»
    inventory_number  VARCHAR(50)  UNIQUE,
    purchase_date     DATE,
    purchase_price    NUMERIC(12, 2) CHECK (purchase_price IS NULL OR purchase_price >= 0),
    condition         VARCHAR(20)  NOT NULL DEFAULT 'working'
                      CHECK (condition IN ('working', 'broken', 'in_repair', 'written_off')),
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_items_room ON items (room_id);


-- ---------------------------------------------------------------------
-- 6. ӨТІНІМДЕР — сынған зат туралы хабарлама (жүйенің негізгі кестесі)
--    Мәртебе: new → in_progress → resolved   (немесе rejected)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS issues (
    id            SERIAL PRIMARY KEY,
    room_id       INTEGER      NOT NULL REFERENCES rooms (id) ON DELETE RESTRICT,
    item_id       INTEGER      REFERENCES items (id) ON DELETE SET NULL,      -- белгілі зат болмауы мүмкін
    category_id   INTEGER      REFERENCES categories (id) ON DELETE SET NULL,
    reporter_id   INTEGER      NOT NULL REFERENCES users (id) ON DELETE RESTRICT, -- кім хабарлады
    assignee_id   INTEGER      REFERENCES users (id) ON DELETE SET NULL,      -- кім жөндейді
    worker_id     INTEGER      REFERENCES workers (id) ON DELETE SET NULL,    -- шақырылған шебер
    title         VARCHAR(150) NOT NULL,
    description   TEXT,
    photo_path    VARCHAR(255),                         -- сынған заттың суреті (камера / файл)
    priority      VARCHAR(10)  NOT NULL DEFAULT 'medium'
                  CHECK (priority IN ('low', 'medium', 'high', 'critical')),
    status        VARCHAR(20)  NOT NULL DEFAULT 'new'
                  CHECK (status IN ('new', 'in_progress', 'resolved', 'rejected')),
    repair_cost   NUMERIC(12, 2) CHECK (repair_cost IS NULL OR repair_cost >= 0),

    -- ЖИ нәтижелері: мәтін бойынша санат пен басымдықты автоматты анықтау
    ai_category_id  INTEGER REFERENCES categories (id) ON DELETE SET NULL,
    ai_priority     VARCHAR(10) CHECK (ai_priority IN ('low', 'medium', 'high', 'critical')),
    ai_confidence   NUMERIC(4, 3) CHECK (ai_confidence BETWEEN 0 AND 1),  -- 0..1
    ai_explanation  TEXT,                                -- ЖИ неге осылай шешті

    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    resolved_at   TIMESTAMPTZ                            -- жөнделген уақыт
);
CREATE INDEX IF NOT EXISTS ix_issues_status   ON issues (status);
CREATE INDEX IF NOT EXISTS ix_issues_room     ON issues (room_id);
CREATE INDEX IF NOT EXISTS ix_issues_reporter ON issues (reporter_id);
CREATE INDEX IF NOT EXISTS ix_issues_created  ON issues (created_at);


-- ---------------------------------------------------------------------
-- 7. ӨТІНІМ МӘРТЕБЕСІНІҢ ТАРИХЫ — «жөнделгенше бақылау»
--    Әр мәртебе өзгерісі осында жазылады (кім, қашан, неге).
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS issue_status_history (
    id          SERIAL PRIMARY KEY,
    issue_id    INTEGER     NOT NULL REFERENCES issues (id) ON DELETE CASCADE,
    old_status  VARCHAR(20),
    new_status  VARCHAR(20) NOT NULL,
    changed_by  INTEGER     REFERENCES users (id) ON DELETE SET NULL,
    comment     TEXT,
    changed_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_status_hist_issue ON issue_status_history (issue_id);


-- ---------------------------------------------------------------------
-- 8. ШЕШІМ ҚАБЫЛДАУ (нұсқаларды салыстыру)
--    Әдіс: SAW (қарапайым салмақталған қосынды).
--    Мысал: «Проекторды жөндеу» vs «Жаңасын сатып алу» vs «Басқа шебер»
--    критерийлер бойынша салыстырылады: баға, мерзім, сапа, кепілдік.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS decision_criteria (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(50)  NOT NULL UNIQUE,
    weight      NUMERIC(4, 3) NOT NULL CHECK (weight > 0 AND weight <= 1),  -- маңыздылығы
    is_benefit  BOOLEAN      NOT NULL,   -- TRUE: көп болған жақсы (сапа); FALSE: аз болған жақсы (баға)
    unit        VARCHAR(20)              -- «теңге», «күн», «балл»
);

CREATE TABLE IF NOT EXISTS repair_options (
    id          SERIAL PRIMARY KEY,
    issue_id    INTEGER      NOT NULL REFERENCES issues (id) ON DELETE CASCADE,
    name        VARCHAR(100) NOT NULL,
    description TEXT,
    score       NUMERIC(6, 4),                      -- SAW есептеген қорытынды балл
    is_chosen   BOOLEAN      NOT NULL DEFAULT FALSE, -- ең тиімді деп таңдалған нұсқа
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS option_values (
    option_id    INTEGER NOT NULL REFERENCES repair_options (id) ON DELETE CASCADE,
    criterion_id INTEGER NOT NULL REFERENCES decision_criteria (id) ON DELETE CASCADE,
    value        NUMERIC(12, 2) NOT NULL,
    PRIMARY KEY (option_id, criterion_id)
);


-- ---------------------------------------------------------------------
-- 9. EMAIL ЖУРНАЛЫ — жіберілген хаттар мен есептер
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS email_log (
    id           SERIAL PRIMARY KEY,
    sender_id    INTEGER      REFERENCES users (id) ON DELETE SET NULL,
    recipient    VARCHAR(255) NOT NULL,
    subject      VARCHAR(255) NOT NULL,
    email_type   VARCHAR(20)  NOT NULL DEFAULT 'report'
                 CHECK (email_type IN ('report', 'reset_code', 'notification')),
    status       VARCHAR(10)  NOT NULL CHECK (status IN ('sent', 'failed')),
    error_text   TEXT,                               -- жіберу сәтсіз болса — себебі
    sent_at      TIMESTAMPTZ  NOT NULL DEFAULT now()
);


-- ---------------------------------------------------------------------
-- 10. ЭКСПОРТТАЛҒАН ЕСЕПТЕР (PDF / Excel / CSV)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reports (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER      REFERENCES users (id) ON DELETE SET NULL,
    title       VARCHAR(150) NOT NULL,
    file_format VARCHAR(10)  NOT NULL CHECK (file_format IN ('pdf', 'xlsx', 'csv')),
    file_path   VARCHAR(255),
    filters     JSONB,                               -- қандай сүзгімен жасалды
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);


-- ---------------------------------------------------------------------
-- 11. ӘРЕКЕТТЕР ТАРИХЫ — пайдаланушы не істеді (кіру, қосу, өзгерту, жою...)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS action_log (
    id          SERIAL PRIMARY KEY,
    user_id     INTEGER     REFERENCES users (id) ON DELETE SET NULL,
    action      VARCHAR(30) NOT NULL,   -- 'login', 'create', 'update', 'delete', 'export', 'email', 'ai'...
    entity      VARCHAR(30),            -- 'issue', 'room', 'item', 'user'...
    entity_id   INTEGER,
    details     JSONB,                  -- қосымша мәлімет (сұраныс, нәтиже)
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_action_user    ON action_log (user_id);
CREATE INDEX IF NOT EXISTS ix_action_created ON action_log (created_at);


-- =====================================================================
-- ТРИГГЕРЛЕР
-- =====================================================================

-- updated_at өрісін автоматты жаңарту
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_users_updated ON users;
CREATE TRIGGER trg_users_updated BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

DROP TRIGGER IF EXISTS trg_issues_updated ON issues;
CREATE TRIGGER trg_issues_updated BEFORE UPDATE ON issues
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Өтінім «resolved» болғанда resolved_at уақытын қою
CREATE OR REPLACE FUNCTION set_resolved_at() RETURNS TRIGGER AS $$
BEGIN
    IF NEW.status = 'resolved' AND OLD.status <> 'resolved' THEN
        NEW.resolved_at = now();
    ELSIF NEW.status <> 'resolved' THEN
        NEW.resolved_at = NULL;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_issues_resolved ON issues;
CREATE TRIGGER trg_issues_resolved BEFORE UPDATE OF status ON issues
    FOR EACH ROW EXECUTE FUNCTION set_resolved_at();


-- =====================================================================
-- КӨРІНІСТЕР (VIEW) — статистика мен графиктер үшін дайын сұраныстар
-- =====================================================================

-- Өтінімдердің толық ақпараты (кесте мен іздеу үшін)
CREATE OR REPLACE VIEW v_issues_full AS
SELECT i.id,
       i.title,
       i.description,
       i.status,
       i.priority,
       b.name        AS building,
       r.number      AS room,
       c.name        AS category,
       it.name       AS item,
       u.full_name   AS reporter,
       u.role        AS reporter_role,
       a.full_name   AS assignee,
       i.repair_cost,
       i.created_at,
       i.resolved_at,
       ROUND(EXTRACT(EPOCH FROM (i.resolved_at - i.created_at)) / 3600, 1) AS repair_hours,
       w.full_name   AS worker,
       w.specialty   AS worker_specialty
FROM issues i
JOIN rooms r          ON r.id = i.room_id
JOIN buildings b      ON b.id = r.building_id
JOIN users u          ON u.id = i.reporter_id
LEFT JOIN categories c ON c.id = i.category_id
LEFT JOIN items it     ON it.id = i.item_id
LEFT JOIN users a      ON a.id = i.assignee_id
LEFT JOIN workers w    ON w.id = i.worker_id;

-- Мәртебе бойынша саны (дөңгелек диаграмма)
CREATE OR REPLACE VIEW v_stats_by_status AS
SELECT status, COUNT(*) AS total
FROM issues
GROUP BY status;

-- Аудитория бойынша статистика (ең көп сынатын аудиториялар)
CREATE OR REPLACE VIEW v_stats_by_room AS
SELECT b.name AS building,
       r.number AS room,
       COUNT(i.id)                                          AS total_issues,
       COUNT(i.id) FILTER (WHERE i.status IN ('new', 'in_progress')) AS open_issues,
       COALESCE(SUM(i.repair_cost), 0)                      AS total_cost
FROM rooms r
JOIN buildings b ON b.id = r.building_id
LEFT JOIN issues i ON i.room_id = r.id
GROUP BY b.name, r.number;

-- Ай бойынша динамика (сызықтық график)
CREATE OR REPLACE VIEW v_stats_by_month AS
SELECT date_trunc('month', created_at)::date AS month,
       COUNT(*)                                       AS created,
       COUNT(*) FILTER (WHERE status = 'resolved')    AS resolved
FROM issues
GROUP BY 1
ORDER BY 1;
