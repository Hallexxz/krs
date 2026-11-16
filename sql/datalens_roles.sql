-- ============================================================
--  Витрины для Yandex DataLens и read-only роль
--
--  Витрины НЕ содержат зашифрованные поля и ПДн.
--  DataLens подключается к CSV-выгрузкам (скрипт export_datalens_csv.py),
--  но эти представления — единый источник SQL-логики витрин.
-- ============================================================

-- Read-only роль для аналитики
-- Создание роли требует CREATEROLE; у art_app его может не быть,
-- поэтому роль также создаёт scripts/setup_postgres.py (от суперпользователя).
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'datalens_ro') THEN
        BEGIN
            EXECUTE 'CREATE ROLE datalens_ro LOGIN PASSWORD ''datalens_ro_pass''';
        EXCEPTION WHEN insufficient_privilege THEN
            RAISE NOTICE 'Нет прав на создание роли datalens_ro — создайте через scripts/setup_postgres.py';
        END;
    END IF;
END $$;

-- ============================================================
-- v_catalog_analytics — каталог: картины, авторы, цены, статусы
-- ============================================================
CREATE OR REPLACE VIEW v_catalog_analytics AS
SELECT
    p.id            AS painting_id,
    p.title,
    a.full_name     AS author_name,
    p.style,
    p.technique,
    p.price,
    p.stock_quantity,
    p.status        AS painting_status,
    p.is_published,
    p.published_at,
    p.created_at,
    p.year_created,
    p.width_cm,
    p.height_cm
FROM paintings p
JOIN authors a ON p.author_id = a.id;

-- ============================================================
-- v_sales_summary — продажи: заказы, позиции, платежи
-- (без реквизитов карт — только last4 и статусы)
-- ============================================================
CREATE OR REPLACE VIEW v_sales_summary AS
SELECT
    o.id              AS order_id,
    o.order_number,
    o.user_id,
    u.username        AS buyer_username,
    o.status          AS order_status,
    o.total_amount,
    o.created_at      AS order_created_at,
    o.paid_at,
    o.cancelled_at,
    oi.painting_id,
    p.title           AS painting_title,
    a.full_name       AS author_name,
    p.style,
    oi.quantity,
    oi.unit_price,
    oi.line_total,
    pay.status        AS payment_status,
    pay.card_last4,
    pay.provider      AS payment_provider,
    pay.transaction_id,
    pay.created_at    AS payment_created_at
FROM orders o
JOIN users u        ON o.user_id = u.id
JOIN order_items oi ON oi.order_id = o.id
JOIN paintings p    ON oi.painting_id = p.id
JOIN authors a      ON p.author_id = a.id
LEFT JOIN payments pay ON pay.order_id = o.id;

-- ============================================================
-- v_classes_load — мастер-классы: вместимость и загрузка
-- ============================================================
CREATE OR REPLACE VIEW v_classes_load AS
SELECT
    mc.id               AS master_class_id,
    mc.title,
    mc.instructor,
    mc.scheduled_at,
    mc.duration_minutes,
    mc.capacity,
    mc.price,
    mc.status           AS class_status,
    mc.room,
    COUNT(e.id) FILTER (WHERE e.status = 'enrolled') AS enrolled_count,
    COUNT(e.id) FILTER (WHERE e.status = 'waitlist') AS waitlist_count,
    COUNT(e.id) FILTER (WHERE e.status = 'attended') AS attended_count,
    COUNT(e.id) FILTER (WHERE e.status = 'no_show')  AS no_show_count,
    mc.capacity - COUNT(e.id) FILTER (WHERE e.status = 'enrolled') AS free_slots
FROM master_classes mc
LEFT JOIN enrollments e ON e.master_class_id = mc.id
GROUP BY mc.id, mc.title, mc.instructor, mc.scheduled_at,
         mc.duration_minutes, mc.capacity, mc.price, mc.status, mc.room;

-- ============================================================
-- v_users_activity — активность пользователей (без ПДн)
-- ============================================================
CREATE OR REPLACE VIEW v_users_activity AS
SELECT
    u.id              AS user_id,
    u.username,
    u.role,
    u.is_active,
    u.created_at,
    u.last_login_at,
    COUNT(DISTINCT o.id)     AS orders_count,
    COALESCE(SUM(o.total_amount), 0) AS total_spent,
    COUNT(DISTINCT e.id)     AS enrollments_count
FROM users u
LEFT JOIN orders o      ON o.user_id = u.id
LEFT JOIN enrollments e ON e.user_id = u.id
GROUP BY u.id, u.username, u.role, u.is_active, u.created_at, u.last_login_at;

-- Права: datalens_ro может только читать витрины
GRANT SELECT ON v_catalog_analytics, v_sales_summary, v_classes_load, v_users_activity TO datalens_ro;
