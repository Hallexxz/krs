-- ============================================================
--  Художественная мастерская — схема базы данных
--  PostgreSQL 16/17
--
--  Этот файл — справочный DDL (документация).
--  Таблицы создаются скриптом scripts/init_db.py через
--  db.create_all() (из SQLAlchemy-моделей).
--
--  Модели — единственный источник правды о схеме.
--  Этот файл поддерживается в соответствии с моделями.
-- ============================================================

-- ВНИМАНИЕ: выполнять через init_db.py, а не вручную.
-- Если выполняете вручную — создайте БД и пользователя заранее:
--   CREATE DATABASE art_workshop;
--   CREATE USER art_app WITH PASSWORD 'art_app_pass';
--   GRANT ALL PRIVILEGES ON DATABASE art_workshop TO art_app;

-- ============================================================
-- 1. users — пользователи (Гость не хранится в БД)
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id                  SERIAL PRIMARY KEY,
    username            VARCHAR(64)  UNIQUE NOT NULL,
    email               VARCHAR(255) UNIQUE NOT NULL,
    password_hash       VARCHAR(60)  NOT NULL,          -- bcrypt хеш
    role                VARCHAR(20)  NOT NULL DEFAULT 'client',
    is_active           BOOLEAN      NOT NULL DEFAULT TRUE,
    -- ПДн (зашифрованы на уровне приложения через Fernet/EncryptedText)
    phone_enc           TEXT,                             -- зашифрованный телефон
    phone_tail          VARCHAR(4),                       -- последние 4 цифры (открыто)
    document_number_enc TEXT,                             -- зашифрованный документ
    document_type       VARCHAR(20),                      -- 'passport', 'inn', ...
    -- Защита от перебора
    failed_login_count  INTEGER      NOT NULL DEFAULT 0,
    locked_until        TIMESTAMPTZ,
    last_login_at       TIMESTAMPTZ,
    created_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_users_role CHECK (role IN ('guest','client','employee','admin'))
);
CREATE INDEX IF NOT EXISTS ix_users_username ON users (username);
CREATE INDEX IF NOT EXISTS ix_users_email    ON users (email);

-- ============================================================
-- 2. user_sessions — серверные сессии
-- ============================================================
CREATE TABLE IF NOT EXISTS user_sessions (
    id           SERIAL PRIMARY KEY,
    user_id      INTEGER      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash   VARCHAR(64)  UNIQUE NOT NULL,            -- SHA-256 хэш токена
    ip_address   VARCHAR(45),
    user_agent   VARCHAR(512),
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    expires_at   TIMESTAMPTZ  NOT NULL,
    last_seen_at TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    revoked_at   TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_user_sessions_user_id      ON user_sessions (user_id);
CREATE INDEX IF NOT EXISTS ix_user_sessions_token_hash   ON user_sessions (token_hash);
CREATE INDEX IF NOT EXISTS ix_user_sessions_user_active  ON user_sessions (user_id, revoked_at);

-- ============================================================
-- 3. audit_logs — журнал аудита
-- ============================================================
CREATE TABLE IF NOT EXISTS audit_logs (
    id           SERIAL PRIMARY KEY,
    user_id      INTEGER      REFERENCES users(id) ON DELETE SET NULL,
    action       VARCHAR(40)  NOT NULL,
    entity_type  VARCHAR(50),
    entity_id    VARCHAR(64),
    ip_address   VARCHAR(45),
    user_agent   VARCHAR(512),
    details      JSONB,
    severity     VARCHAR(10)  NOT NULL DEFAULT 'INFO',
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_action  ON audit_logs (action);
CREATE INDEX IF NOT EXISTS ix_audit_logs_user    ON audit_logs (user_id);
CREATE INDEX IF NOT EXISTS ix_audit_logs_created ON audit_logs (created_at);

-- ============================================================
-- 4. authors — авторы картин (ученики мастерской)
-- ============================================================
CREATE TABLE IF NOT EXISTS authors (
    id         SERIAL PRIMARY KEY,
    full_name  VARCHAR(200) NOT NULL,
    bio        TEXT,
    created_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================
-- 5. paintings — картины (ОСНОВНАЯ таблица, ≥5000 записей)
-- ============================================================
CREATE TABLE IF NOT EXISTS paintings (
    id             SERIAL PRIMARY KEY,
    title          VARCHAR(300)  NOT NULL,
    description    TEXT,
    author_id      INTEGER       NOT NULL REFERENCES authors(id) ON DELETE RESTRICT,
    style          VARCHAR(50),
    technique      VARCHAR(50),
    width_cm       INTEGER,
    height_cm      INTEGER,
    year_created   INTEGER,
    price          NUMERIC(12,2) NOT NULL DEFAULT 0,
    currency       VARCHAR(3)    NOT NULL DEFAULT 'RUB',
    stock_quantity INTEGER       NOT NULL DEFAULT 1,
    status         VARCHAR(20)   NOT NULL DEFAULT 'on_sale',
    image_path     VARCHAR(500),
    is_published   BOOLEAN       NOT NULL DEFAULT FALSE,
    published_by   INTEGER       REFERENCES users(id) ON DELETE SET NULL,
    published_at   TIMESTAMPTZ,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    updated_at     TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_paintings_price  CHECK (price >= 0),
    CONSTRAINT ck_paintings_stock  CHECK (stock_quantity >= 0),
    CONSTRAINT ck_paintings_status CHECK (status IN ('draft','on_sale','reserved','sold','archived'))
);
CREATE INDEX IF NOT EXISTS ix_paintings_author_id    ON paintings (author_id);
CREATE INDEX IF NOT EXISTS ix_paintings_status       ON paintings (status);
CREATE INDEX IF NOT EXISTS ix_paintings_style        ON paintings (style);
CREATE INDEX IF NOT EXISTS ix_paintings_status_price ON paintings (status, price);
CREATE INDEX IF NOT EXISTS ix_paintings_author_status ON paintings (author_id, status);

-- ============================================================
-- 6. master_classes — мастер-классы
-- ============================================================
CREATE TABLE IF NOT EXISTS master_classes (
    id               SERIAL PRIMARY KEY,
    title            VARCHAR(300)  NOT NULL,
    description      TEXT,
    instructor       VARCHAR(200),
    scheduled_at     TIMESTAMPTZ   NOT NULL,
    duration_minutes INTEGER       NOT NULL DEFAULT 90,
    capacity         INTEGER       NOT NULL DEFAULT 10,
    price            NUMERIC(12,2) NOT NULL DEFAULT 0,
    currency         VARCHAR(3)    NOT NULL DEFAULT 'RUB',
    status           VARCHAR(20)   NOT NULL DEFAULT 'planned',
    room             VARCHAR(100),
    created_by       INTEGER       REFERENCES users(id) ON DELETE SET NULL,
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_master_classes_capacity CHECK (capacity > 0),
    CONSTRAINT ck_master_classes_price    CHECK (price >= 0),
    CONSTRAINT ck_master_classes_status   CHECK (status IN ('planned','in_progress','completed','cancelled'))
);
CREATE INDEX IF NOT EXISTS ix_master_classes_scheduled_at ON master_classes (scheduled_at);

-- ============================================================
-- 7. enrollments — записи на мастер-классы
-- ============================================================
CREATE TABLE IF NOT EXISTS enrollments (
    id               SERIAL PRIMARY KEY,
    master_class_id  INTEGER      NOT NULL REFERENCES master_classes(id) ON DELETE CASCADE,
    user_id          INTEGER      NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status           VARCHAR(20)  NOT NULL DEFAULT 'enrolled',
    enrolled_at      TIMESTAMPTZ  NOT NULL DEFAULT NOW(),
    cancelled_at     TIMESTAMPTZ,
    CONSTRAINT uq_enrollments_class_user UNIQUE (master_class_id, user_id),
    CONSTRAINT ck_enrollments_status CHECK (status IN ('enrolled','waitlist','cancelled','attended','no_show'))
);
CREATE INDEX IF NOT EXISTS ix_enrollments_master_class_id ON enrollments (master_class_id);
CREATE INDEX IF NOT EXISTS ix_enrollments_user_id         ON enrollments (user_id);
CREATE INDEX IF NOT EXISTS ix_enrollments_class_status    ON enrollments (master_class_id, status);

-- ============================================================
-- 8. orders — заказы
-- ============================================================
CREATE TABLE IF NOT EXISTS orders (
    id            SERIAL PRIMARY KEY,
    order_number  VARCHAR(20)   UNIQUE NOT NULL,
    user_id       INTEGER       NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
    status        VARCHAR(20)   NOT NULL DEFAULT 'pending_payment',
    total_amount  NUMERIC(12,2) NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    updated_at    TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    paid_at       TIMESTAMPTZ,
    cancelled_at  TIMESTAMPTZ,
    comment       TEXT,
    CONSTRAINT ck_orders_total  CHECK (total_amount >= 0),
    CONSTRAINT ck_orders_status CHECK (status IN ('pending_payment','paid','processing','completed','cancelled','refunded'))
);
CREATE INDEX IF NOT EXISTS ix_orders_order_number ON orders (order_number);
CREATE INDEX IF NOT EXISTS ix_orders_user_id      ON orders (user_id);
CREATE INDEX IF NOT EXISTS ix_orders_user_status  ON orders (user_id, status);
CREATE INDEX IF NOT EXISTS ix_orders_created      ON orders (created_at);

-- ============================================================
-- 9. order_items — позиции заказов
-- ============================================================
CREATE TABLE IF NOT EXISTS order_items (
    id          SERIAL PRIMARY KEY,
    order_id    INTEGER       NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    painting_id INTEGER       NOT NULL REFERENCES paintings(id) ON DELETE RESTRICT,
    quantity    INTEGER       NOT NULL DEFAULT 1,
    unit_price  NUMERIC(12,2) NOT NULL,
    line_total  NUMERIC(12,2) NOT NULL,
    CONSTRAINT uq_order_items_order_painting UNIQUE (order_id, painting_id),
    CONSTRAINT ck_order_items_quantity CHECK (quantity > 0),
    CONSTRAINT ck_order_items_price   CHECK (unit_price >= 0)
);
CREATE INDEX IF NOT EXISTS ix_order_items_order_id    ON order_items (order_id);
CREATE INDEX IF NOT EXISTS ix_order_items_painting_id ON order_items (painting_id);

-- ============================================================
-- 10. payments — платежи (имитация, реквизиты шифруются)
-- ============================================================
CREATE TABLE IF NOT EXISTS payments (
    id               SERIAL PRIMARY KEY,
    order_id         INTEGER       NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    amount           NUMERIC(12,2) NOT NULL,
    status           VARCHAR(20)   NOT NULL DEFAULT 'initiated',
    provider         VARCHAR(50)   NOT NULL DEFAULT 'internal_simulation',
    card_number_enc  TEXT,                                -- зашифрованный номер карты
    card_holder_enc  TEXT,                                -- зашифрованное имя держателя
    card_exp_month   INTEGER,
    card_exp_year    INTEGER,
    card_last4       VARCHAR(4),                          -- последние 4 цифры (открыто)
    transaction_id   VARCHAR(64)   UNIQUE NOT NULL,
    attempt_count    INTEGER       NOT NULL DEFAULT 1,
    error_code       VARCHAR(50),
    created_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ   NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_payments_amount CHECK (amount >= 0),
    CONSTRAINT ck_payments_status CHECK (status IN ('initiated','approved','declined','refunded'))
);
CREATE INDEX IF NOT EXISTS ix_payments_order_id       ON payments (order_id);
CREATE INDEX IF NOT EXISTS ix_payments_transaction_id ON payments (transaction_id);
