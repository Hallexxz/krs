"""
Модель журнала аудита (таблица audit_logs).

Фиксирует все значимые события: вход, выход, блокировки,
отказы доступа, блокировки CSRF, расшифровку ПДн и т.д.

Нужна для этапа 4: скриншоты блока «как система логирует
некорректные действия».
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, DateTime, ForeignKey,
)
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB
from app.extensions import db


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'

    id = Column(Integer, primary_key=True)

    # Кто совершил действие (NULL — неаутентифицированный пользователь)
    user_id = Column(
        Integer, ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True, index=True,
    )

    # Что произошло (значение из AuditAction)
    action = Column(String(40), nullable=False, index=True)

    # Над какой сущностью (painting, order, user, route, ...)
    entity_type = Column(String(50), nullable=True)
    entity_id = Column(String(64), nullable=True)

    # Откуда (для расследования инцидентов)
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(512), nullable=True)

    # Дополнительные детали (JSONB на PostgreSQL, JSON на других СУБД)
    details = Column(
        JSON().with_variant(JSONB(), 'postgresql'),
        nullable=True,
    )

    # INFO / WARN / ERROR
    severity = Column(String(10), nullable=False, default='INFO')

    created_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
        index=True,
    )

    def __repr__(self):
        return f'<AuditLog {self.id} {self.action}>'
