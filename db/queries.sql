-- Запросы к демо-данным из db/seed.sql.
-- Запуск: make psql, затем \i queries.sql (или psql -f queries.sql).
-- Ожидаемые результаты указаны в docs/hw-03.md.

-- 1. Клубы и их афиша: у каждого клуба — число опубликованных мероприятий.
-- LEFT JOIN оставляет в результате клубы без опубликованных мероприятий (с нулём),
-- сортировка — по числу мероприятий, от большего.
SELECT c.name,
       count(e.id) AS published
FROM clubs c
         LEFT JOIN events e
                   ON e.club_id = c.id
                       AND e.status = 'published'
GROUP BY c.id, c.name
ORDER BY published DESC, c.name;

-- 2. Организаторы: все клубы одного организатора одной строкой,
-- названия внутри строки — по алфавиту.
SELECT u.full_name,
       string_agg(c.name, ', ' ORDER BY c.name) AS clubs
FROM users u
         JOIN club_organizers co ON co.user_id = u.id
         JOIN clubs c ON c.id = co.club_id
GROUP BY u.id, u.full_name
ORDER BY u.full_name;

-- 3. Активные студенты: у кого две и больше активных записей,
-- и сколько их. Отменённые записи не считаются.
SELECT u.full_name,
       count(*) AS count
FROM registrations r
         JOIN users u ON u.id = r.user_id
WHERE r.status = 'active'
GROUP BY u.id, u.full_name
HAVING count(*) >= 2
ORDER BY count DESC, u.full_name;

-- 4. Загрузка аудиторий в ноябре 2026: часы, занятые мероприятиями
-- на модерации и опубликованными. Отменённые не считаются,
-- аудитория без мероприятий попадает в результат с нулём.
-- Разность timestamptz — интервал; extract(epoch ...) переводит его в секунды.
SELECT r.name,
       round(coalesce(sum(extract(epoch FROM (e.ends_at - e.starts_at))), 0) / 3600, 2) AS hours
FROM rooms r
         LEFT JOIN events e
                   ON e.room_id = r.id
                       AND e.status IN ('pending', 'published')
                       AND e.starts_at >= timestamptz '2026-11-01 00:00+07'
                       AND e.starts_at < timestamptz '2026-12-01 00:00+07'
GROUP BY r.id, r.name
ORDER BY hours DESC, r.name;

-- 5. Мероприятия с тегом «IT» по времени начала.
SELECT e.title,
       e.starts_at
FROM events e
         JOIN event_tags et ON et.event_id = e.id
         JOIN tags t ON t.id = et.tag_id
WHERE t.name = 'IT'
ORDER BY e.starts_at;
