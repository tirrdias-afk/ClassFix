-- =====================================================================
--  ClassFix — бастапқы анықтамалық деректер
--  schema.sql-ден кейін іске қосылады. Қайта іске қосса, қайталанбайды.
--  Пайдаланушылар мұнда жоқ: әкімшіні init_db.py жасайды.
-- =====================================================================

-- Зат санаттары
INSERT INTO categories (name, description) VALUES
    ('Жиһаз',        'Парта, орындық, шкаф, тақта'),
    ('Электроника',  'Проектор, компьютер, монитор, динамик'),
    ('Электр',       'Розетка, шам, ажыратқыш, сым'),
    ('Сантехника',   'Құбыр, радиатор, кран'),
    ('Терезе/Есік',  'Терезе, әйнек, есік, құлып'),
    ('Желі',         'Wi-Fi, интернет кабелі, роутер'),
    ('Басқа',        'Басқа санаттарға кірмейтін ақаулар')
ON CONFLICT (name) DO NOTHING;

-- Шешім қабылдау критерийлері (салмақтардың қосындысы = 1)
INSERT INTO decision_criteria (name, weight, is_benefit, unit) VALUES
    ('Баға',      0.35, FALSE, 'теңге'),   -- арзан болған жақсы
    ('Мерзім',    0.25, FALSE, 'күн'),     -- тез болған жақсы
    ('Сапа',      0.25, TRUE,  'балл'),    -- 1..10, жоғары болған жақсы
    ('Кепілдік',  0.15, TRUE,  'ай')       -- ұзақ болған жақсы
ON CONFLICT (name) DO NOTHING;

-- 7 корпус (основной БД → корпус 1..7)
INSERT INTO buildings (name)
SELECT n || '-корпус' FROM generate_series(1, 7) AS n
ON CONFLICT (name) DO NOTHING;

-- 7-корпус: 12 қабат
INSERT INTO floors (building_id, number)
SELECT b.id, f FROM buildings b, generate_series(1, 12) AS f
WHERE b.name = '7-корпус'
ON CONFLICT (building_id, number) DO NOTHING;

-- 7-корпус: әр қабатта 8 кабинет, нөмірі = қабат·100 + реттік нөмір
-- (1-қабат: 101–108, 5-қабат: 501–508, 12-қабат: 1201–1208)
INSERT INTO rooms (building_id, floor_id, number)
SELECT fl.building_id, fl.id, (fl.number * 100 + k)::text
FROM floors fl
JOIN buildings b ON b.id = fl.building_id AND b.name = '7-корпус'
CROSS JOIN generate_series(1, 8) AS k
ON CONFLICT (building_id, number) DO NOTHING;

-- Жұмысшылар (шеберлер): мамандығы санатқа сәйкес
INSERT INTO workers (full_name, specialty, category_id, phone)
SELECT v.full_name, v.specialty, c.id, v.phone
FROM (VALUES
    ('Серік Ахметов',     'Электрик',              'Электр',       '+7 701 100 10 01'),
    ('Бақыт Нұрланұлы',   'Электрик',              'Электр',       '+7 701 100 10 02'),
    ('Арман Қасымов',     'Сантехник',             'Сантехника',   '+7 701 100 20 01'),
    ('Ержан Сейітов',     'IT-маман',              'Электроника',  '+7 701 100 30 01'),
    ('Айдос Мұратов',     'IT-маман',              'Электроника',  '+7 701 100 30 02'),
    ('Дәурен Әлиев',      'Желі әкімшісі',         'Желі',         '+7 701 100 40 01'),
    ('Марат Оспанов',     'Ұста (жиһаз)',          'Жиһаз',        '+7 701 100 50 01'),
    ('Нұрлан Беков',      'Терезе-есік шебері',    'Терезе/Есік',  '+7 701 100 60 01'),
    ('Асқар Төлегенов',   'Шаруашылық қызметкері', 'Басқа',        '+7 701 100 70 01')
) AS v(full_name, specialty, category, phone)
JOIN categories c ON c.name = v.category
ON CONFLICT (full_name) DO NOTHING;
