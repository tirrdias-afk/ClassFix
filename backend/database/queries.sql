-- =====================================================================
--  ClassFix — pgAdmin-де қарауға арналған дайын сұраныстар
--  pgAdmin: Classfix базасы → Tools → Query Tool → керек сұранысты
--  белгілеп, F5 (немесе ▶) басыңыз.
-- =====================================================================

-- 1. Барлық өтінімдер толық ақпаратымен (VIEW)
SELECT * FROM v_issues_full ORDER BY created_at DESC;

-- 2. Мәртебе бойынша саны
SELECT * FROM v_stats_by_status;

-- 3. Ең жиі сынатын аудиториялар
SELECT * FROM v_stats_by_room ORDER BY total_issues DESC;

-- 4. Ай бойынша динамика
SELECT * FROM v_stats_by_month;

-- 5. Пайдаланушылар (құпиясөз хэші көрінбейді)
SELECT id, full_name, email, role, department, is_active, created_at
FROM users ORDER BY role, full_name;

-- 6. Бір өтінімнің мәртебе тарихы (1 орнына керек нөмірді жазыңыз)
SELECT h.changed_at, h.old_status, h.new_status, u.full_name AS who, h.comment
FROM issue_status_history h
LEFT JOIN users u ON u.id = h.changed_by
WHERE h.issue_id = 1
ORDER BY h.changed_at;

-- 7. Аудиториядағы заттар және олардың күйі
SELECT b.name AS building, r.number AS room, i.name, c.name AS category,
       i.inventory_number, i.purchase_price, i.condition
FROM items i
JOIN rooms r      ON r.id = i.room_id
JOIN buildings b  ON b.id = r.building_id
JOIN categories c ON c.id = i.category_id
ORDER BY b.name, r.number, i.name;

-- 8. Санат бойынша жөндеу шығыны
SELECT c.name AS category, COUNT(*) AS resolved, SUM(i.repair_cost) AS total_cost,
       ROUND(AVG(i.repair_cost)) AS avg_cost
FROM issues i JOIN categories c ON c.id = i.category_id
WHERE i.status = 'resolved'
GROUP BY c.name ORDER BY total_cost DESC;

-- 9. Орташа жөндеу уақыты (сағат) басымдық бойынша
SELECT priority, ROUND(AVG(EXTRACT(EPOCH FROM resolved_at - created_at) / 3600), 1) AS avg_hours
FROM issues WHERE resolved_at IS NOT NULL
GROUP BY priority ORDER BY avg_hours;

-- 10. Соңғы 50 әрекет (әрекеттер тарихы)
SELECT a.created_at, u.full_name, a.action, a.entity, a.entity_id, a.details
FROM action_log a LEFT JOIN users u ON u.id = a.user_id
ORDER BY a.created_at DESC LIMIT 50;
