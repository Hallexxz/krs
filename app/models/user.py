"""
Модель пользователя (таблица users).

Хранит учётные данные, роль, ПДн (зашифрованные) и
поля для защиты от перебора паролей.

UserMixin от Flask-Login даёт свойства is_authenticated,
is_active, get_id() — необходимые для работы сессий.
"""
from datetime import datetime, timezone
from flask_login import UserMixin
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, CheckConstraint,
)
from app.extensions import db
from app.security.types import EncryptedText


class User(db.Model, UserMixin):
    __tablename__ = 'users'
    __table_args__ = (
        CheckConstraint(
            "role IN ('guest', 'client', 'employee', 'admin')",
            name='ck_users_role',
        ),
    )

    id = Column(Integer, primary_key=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(255), unique=True, nullable=False, index=True)

    # Хеш пароля (bcrypt, 60 символов). Никогда не хранится открытый пароль.
    password_hash = Column(String(60), nullable=False)

    # Роль для матрицы доступа
    role = Column(String(20), nullable=False, default='client')

    # Флаг блокировки аккаунта (True = активен, False = заблокирован админом)
    is_active = Column(Boolean, nullable=False, default=True)

    # --- ПДн (шифруются «на лету» через EncryptedText) ---
    phone_enc = Column(EncryptedText, nullable=True)
    phone_tail = Column(String(4), nullable=True)          # последние 4 цифры (открыто, для UX)
    document_number_enc = Column(EncryptedText, nullable=True)  # паспорт/ИНН
    document_type = Column(String(20), nullable=True)       # 'passport', 'inn', ...

    # --- Защита от перебора паролей ---
    failed_login_count = Column(Integer, nullable=False, default=0)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # --- Связи ---
    sessions = db.relationship(
        'UserSession', backref='user', lazy='dynamic',
        cascade='all, delete-orphan',
    )
    paintings_published = db.relationship(
        'Painting', backref='publisher',
        foreign_keys='Painting.published_by', lazy='dynamic',
    )
    orders = db.relationship('Order', backref='user', lazy='dynamic')
    enrollments = db.relationship('Enrollment', backref='user', lazy='dynamic')
    audit_logs = db.relationship('AuditLog', backref='user', lazy='dynamic')

    # --- Удобные методы ---
    def is_admin(self):
        return self.role == 'admin'

    def is_employee(self):
        return self.role == 'employee'

    def is_client(self):
        return self.role == 'client'

    @property
    def phone_masked(self):
        """Маскированный телефон для отображения в UI."""
        if self.phone_tail:
            return f'+7 ••• ••• {self.phone_tail}'
        return None

    def __repr__(self):
        return f'<User {self.username}>'
