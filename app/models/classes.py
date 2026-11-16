"""
Мастер-классы и записи на них.

enrollments — таблица записей клиентов на мастер-классы.
UNIQUE(master_class_id, user_id) — один клиент не может
записаться дважды на один мастер-класс.
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, DateTime, ForeignKey, Numeric,
    Text, CheckConstraint, UniqueConstraint, Index,
)
from app.extensions import db


class MasterClass(db.Model):
    """Мастер-класс — учебное занятие, на которое записываются клиенты."""
    __tablename__ = 'master_classes'
    __table_args__ = (
        CheckConstraint("capacity > 0", name='ck_master_classes_capacity'),
        CheckConstraint("price >= 0", name='ck_master_classes_price'),
        CheckConstraint(
            "status IN ('planned', 'in_progress', 'completed', 'cancelled')",
            name='ck_master_classes_status',
        ),
    )

    id = Column(Integer, primary_key=True)
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)
    instructor = Column(String(200), nullable=True)

    scheduled_at = Column(DateTime(timezone=True), nullable=False, index=True)
    duration_minutes = Column(Integer, nullable=False, default=90)
    capacity = Column(Integer, nullable=False, default=10)

    price = Column(Numeric(12, 2), nullable=False, default=0)
    currency = Column(String(3), nullable=False, default='RUB')
    status = Column(String(20), nullable=False, default='planned')
    room = Column(String(100), nullable=True)

    created_by = Column(
        Integer, ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    created_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    enrollments = db.relationship(
        'Enrollment', backref='master_class', lazy='dynamic',
    )

    def __repr__(self):
        return f'<MasterClass {self.id} {self.title!r}>'


class Enrollment(db.Model):
    """Запись клиента на мастер-класс."""
    __tablename__ = 'enrollments'
    __table_args__ = (
        UniqueConstraint(
            'master_class_id', 'user_id',
            name='uq_enrollments_class_user',
        ),
        CheckConstraint(
            "status IN ('enrolled', 'waitlist', 'cancelled', 'attended', 'no_show')",
            name='ck_enrollments_status',
        ),
        Index('ix_enrollments_class_status', 'master_class_id', 'status'),
    )

    id = Column(Integer, primary_key=True)
    master_class_id = Column(
        Integer, ForeignKey('master_classes.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    user_id = Column(
        Integer, ForeignKey('users.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    status = Column(String(20), nullable=False, default='enrolled')
    enrolled_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    cancelled_at = Column(DateTime(timezone=True), nullable=True)

    def __repr__(self):
        return f'<Enrollment class={self.master_class_id} user={self.user_id}>'
