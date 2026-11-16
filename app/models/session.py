"""
Модель серверной сессии (таблица user_sessions).

Сессии хранятся в БД, а не только в cookie — это позволяет:
  - отзывать сессии (принудительный выход);
  - отслеживать активные входы (IP, user-agent);
  - ограничивать время жизни (idle и absolute timeout).

В cookie хранится только случайный токен; в БД — его SHA-256 хэш.
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, DateTime, ForeignKey, Index,
)
from app.extensions import db


class UserSession(db.Model):
    __tablename__ = 'user_sessions'
    __table_args__ = (
        Index('ix_user_sessions_user_active', 'user_id', 'revoked_at'),
    )

    id = Column(Integer, primary_key=True)
    user_id = Column(
        Integer, ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )

    # SHA-256 хэш токена (сам токен — только в cookie)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)

    ip_address = Column(String(45), nullable=True)      # IPv4 или IPv6
    user_agent = Column(String(512), nullable=True)

    created_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    expires_at = Column(DateTime(timezone=True), nullable=False)
    last_seen_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    revoked_at = Column(DateTime(timezone=True), nullable=True)

    def is_valid(self):
        """Проверка: сессия не отозвана и не истекла."""
        now = datetime.now(timezone.utc)
        if self.revoked_at is not None:
            return False
        if self.expires_at:
            exp = self.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if now > exp:
                return False
        return True

    def __repr__(self):
        return f'<UserSession id={self.id} user_id={self.user_id}>'
