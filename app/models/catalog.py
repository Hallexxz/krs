"""
Каталог: авторы (ученики) и картины.

paintings — ОСНОВНАЯ таблица для требования этапа 2 (≥5000 записей).
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, DateTime, ForeignKey, Boolean,
    Numeric, Text, CheckConstraint, Index,
)
from app.extensions import db


class Author(db.Model):
    """Автор картины (ученик художественной мастерской). Справочник, не роль."""
    __tablename__ = 'authors'

    id = Column(Integer, primary_key=True)
    full_name = Column(String(200), nullable=False)
    bio = Column(Text, nullable=True)
    created_by = Column(
        Integer, ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    created_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )

    paintings = db.relationship('Painting', backref='author', lazy='dynamic')

    def __repr__(self):
        return f'<Author {self.full_name}>'


class Painting(db.Model):
    """Картина — единица каталога."""
    __tablename__ = 'paintings'
    __table_args__ = (
        CheckConstraint("price >= 0", name='ck_paintings_price'),
        CheckConstraint("stock_quantity >= 0", name='ck_paintings_stock'),
        CheckConstraint(
            "status IN ('draft', 'on_sale', 'reserved', 'sold', 'archived')",
            name='ck_paintings_status',
        ),
        Index('ix_paintings_status_price', 'status', 'price'),
        Index('ix_paintings_author_status', 'author_id', 'status'),
    )

    id = Column(Integer, primary_key=True)
    title = Column(String(300), nullable=False)
    description = Column(Text, nullable=True)

    author_id = Column(
        Integer, ForeignKey('authors.id', ondelete='RESTRICT'),
        nullable=False, index=True,
    )

    style = Column(String(50), nullable=True, index=True)       # масло, акварель, ...
    technique = Column(String(50), nullable=True)
    width_cm = Column(Integer, nullable=True)
    height_cm = Column(Integer, nullable=True)
    year_created = Column(Integer, nullable=True)

    # NUMERIC(12,2) — деньги хранятся как Decimal, не float
    price = Column(Numeric(12, 2), nullable=False, default=0)
    currency = Column(String(3), nullable=False, default='RUB')

    # Остаток: 1 для уникального оригинала, >1 для тиража/репродукции
    stock_quantity = Column(Integer, nullable=False, default=1)

    status = Column(String(20), nullable=False, default='on_sale', index=True)
    image_path = Column(String(500), nullable=True)  # путь к файлу (пока placeholder)

    is_published = Column(Boolean, nullable=False, default=False)
    published_by = Column(
        Integer, ForeignKey('users.id', ondelete='SET NULL'),
        nullable=True,
    )
    published_at = Column(DateTime(timezone=True), nullable=True)

    created_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    order_items = db.relationship('OrderItem', backref='painting', lazy='dynamic')

    def __repr__(self):
        return f'<Painting {self.id} {self.title!r}>'
