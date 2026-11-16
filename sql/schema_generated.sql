-- Автоматически сгенерировано из SQLAlchemy-моделей
-- Источник правды: app/models/*.py
-- Файл sql/schema.sql — справочный DDL, поддерживается в соответствии с моделями

-- Table: audit_logs

CREATE TABLE audit_logs (
	id SERIAL NOT NULL, 
	user_id INTEGER, 
	action VARCHAR(40) NOT NULL, 
	entity_type VARCHAR(50), 
	entity_id VARCHAR(64), 
	ip_address VARCHAR(45), 
	user_agent VARCHAR(512), 
	details JSONB, 
	severity VARCHAR(10) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
)


;

-- Table: authors

CREATE TABLE authors (
	id SERIAL NOT NULL, 
	full_name VARCHAR(200) NOT NULL, 
	bio TEXT, 
	created_by INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL
)


;

-- Table: enrollments

CREATE TABLE enrollments (
	id SERIAL NOT NULL, 
	master_class_id INTEGER NOT NULL, 
	user_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	enrolled_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	cancelled_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_enrollments_class_user UNIQUE (master_class_id, user_id), 
	CONSTRAINT ck_enrollments_status CHECK (status IN ('enrolled', 'waitlist', 'cancelled', 'attended', 'no_show')), 
	FOREIGN KEY(master_class_id) REFERENCES master_classes (id) ON DELETE CASCADE, 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
)


;

-- Table: master_classes

CREATE TABLE master_classes (
	id SERIAL NOT NULL, 
	title VARCHAR(300) NOT NULL, 
	description TEXT, 
	instructor VARCHAR(200), 
	scheduled_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	duration_minutes INTEGER NOT NULL, 
	capacity INTEGER NOT NULL, 
	price NUMERIC(12, 2) NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	room VARCHAR(100), 
	created_by INTEGER, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_master_classes_capacity CHECK (capacity > 0), 
	CONSTRAINT ck_master_classes_price CHECK (price >= 0), 
	CONSTRAINT ck_master_classes_status CHECK (status IN ('planned', 'in_progress', 'completed', 'cancelled')), 
	FOREIGN KEY(created_by) REFERENCES users (id) ON DELETE SET NULL
)


;

-- Table: order_items

CREATE TABLE order_items (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	painting_id INTEGER NOT NULL, 
	quantity INTEGER NOT NULL, 
	unit_price NUMERIC(12, 2) NOT NULL, 
	line_total NUMERIC(12, 2) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_order_items_order_painting UNIQUE (order_id, painting_id), 
	CONSTRAINT ck_order_items_quantity CHECK (quantity > 0), 
	CONSTRAINT ck_order_items_price CHECK (unit_price >= 0), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE, 
	FOREIGN KEY(painting_id) REFERENCES paintings (id) ON DELETE RESTRICT
)


;

-- Table: orders

CREATE TABLE orders (
	id SERIAL NOT NULL, 
	order_number VARCHAR(20) NOT NULL, 
	user_id INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	total_amount NUMERIC(12, 2) NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	paid_at TIMESTAMP WITH TIME ZONE, 
	cancelled_at TIMESTAMP WITH TIME ZONE, 
	comment TEXT, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_orders_total CHECK (total_amount >= 0), 
	CONSTRAINT ck_orders_status CHECK (status IN ('pending_payment','paid','processing','completed','cancelled','refunded')), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE RESTRICT
)


;

-- Table: paintings

CREATE TABLE paintings (
	id SERIAL NOT NULL, 
	title VARCHAR(300) NOT NULL, 
	description TEXT, 
	author_id INTEGER NOT NULL, 
	style VARCHAR(50), 
	technique VARCHAR(50), 
	width_cm INTEGER, 
	height_cm INTEGER, 
	year_created INTEGER, 
	price NUMERIC(12, 2) NOT NULL, 
	currency VARCHAR(3) NOT NULL, 
	stock_quantity INTEGER NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	image_path VARCHAR(500), 
	is_published BOOLEAN NOT NULL, 
	published_by INTEGER, 
	published_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_paintings_price CHECK (price >= 0), 
	CONSTRAINT ck_paintings_stock CHECK (stock_quantity >= 0), 
	CONSTRAINT ck_paintings_status CHECK (status IN ('draft', 'on_sale', 'reserved', 'sold', 'archived')), 
	FOREIGN KEY(author_id) REFERENCES authors (id) ON DELETE RESTRICT, 
	FOREIGN KEY(published_by) REFERENCES users (id) ON DELETE SET NULL
)


;

-- Table: payments

CREATE TABLE payments (
	id SERIAL NOT NULL, 
	order_id INTEGER NOT NULL, 
	amount NUMERIC(12, 2) NOT NULL, 
	status VARCHAR(20) NOT NULL, 
	provider VARCHAR(50) NOT NULL, 
	card_number_enc TEXT, 
	card_holder_enc TEXT, 
	card_exp_month INTEGER, 
	card_exp_year INTEGER, 
	card_last4 VARCHAR(4), 
	transaction_id VARCHAR(64) NOT NULL, 
	attempt_count INTEGER NOT NULL, 
	error_code VARCHAR(50), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_payments_amount CHECK (amount >= 0), 
	CONSTRAINT ck_payments_status CHECK (status IN ('initiated','approved','declined','refunded')), 
	FOREIGN KEY(order_id) REFERENCES orders (id) ON DELETE CASCADE
)


;

-- Table: user_sessions

CREATE TABLE user_sessions (
	id SERIAL NOT NULL, 
	user_id INTEGER NOT NULL, 
	token_hash VARCHAR(64) NOT NULL, 
	ip_address VARCHAR(45), 
	user_agent VARCHAR(512), 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	expires_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	last_seen_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	revoked_at TIMESTAMP WITH TIME ZONE, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
)


;

-- Table: users

CREATE TABLE users (
	id SERIAL NOT NULL, 
	username VARCHAR(64) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	password_hash VARCHAR(60) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	phone_enc TEXT, 
	phone_tail VARCHAR(4), 
	document_number_enc TEXT, 
	document_type VARCHAR(20), 
	failed_login_count INTEGER NOT NULL, 
	locked_until TIMESTAMP WITH TIME ZONE, 
	last_login_at TIMESTAMP WITH TIME ZONE, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_users_role CHECK (role IN ('guest', 'client', 'employee', 'admin'))
)


;

CREATE INDEX ix_audit_logs_action ON audit_logs (action)
;

CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at)
;

CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id)
;

CREATE INDEX ix_enrollments_class_status ON enrollments (master_class_id, status)
;

CREATE INDEX ix_enrollments_master_class_id ON enrollments (master_class_id)
;

CREATE INDEX ix_enrollments_user_id ON enrollments (user_id)
;

CREATE INDEX ix_master_classes_scheduled_at ON master_classes (scheduled_at)
;

CREATE INDEX ix_order_items_order_id ON order_items (order_id)
;

CREATE INDEX ix_order_items_painting_id ON order_items (painting_id)
;

CREATE UNIQUE INDEX ix_orders_order_number ON orders (order_number)
;

CREATE INDEX ix_orders_created ON orders (created_at)
;

CREATE INDEX ix_orders_user_id ON orders (user_id)
;

CREATE INDEX ix_orders_user_status ON orders (user_id, status)
;

CREATE INDEX ix_paintings_style ON paintings (style)
;

CREATE INDEX ix_paintings_status_price ON paintings (status, price)
;

CREATE INDEX ix_paintings_author_id ON paintings (author_id)
;

CREATE INDEX ix_paintings_author_status ON paintings (author_id, status)
;

CREATE INDEX ix_paintings_status ON paintings (status)
;

CREATE UNIQUE INDEX ix_payments_transaction_id ON payments (transaction_id)
;

CREATE INDEX ix_payments_order_id ON payments (order_id)
;

CREATE INDEX ix_user_sessions_user_id ON user_sessions (user_id)
;

CREATE INDEX ix_user_sessions_user_active ON user_sessions (user_id, revoked_at)
;

CREATE UNIQUE INDEX ix_user_sessions_token_hash ON user_sessions (token_hash)
;

CREATE UNIQUE INDEX ix_users_username ON users (username)
;

CREATE UNIQUE INDEX ix_users_email ON users (email)
;
