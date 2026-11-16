"""
Продажи: заказы, позиции заказов, платежи.

order_items.unit_price — СНАПШОТ цены на момент покупки
(если цена картины потом изменится, старые заказы сохраняют корректную сумму).

payments: номер карты и имя держателя шифруются (EncryptedText),
card_last4 хранится открыто для аналитики и отображения.
"""
from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, DateTime, ForeignKey, Numeric,
    Text, CheckConstraint, UniqueConstraint, Index,
)
from app.extensions import db
from app.security.types import EncryptedText


class Order(db.Model):
    """Заказ клиента."""
    __tablename__ = 'orders'
    __table_args__ = (
        CheckConstraint("total_amount >= 0", name='ck_orders_total'),
        CheckConstraint(
            "status IN ('pending_payment','paid','processing','completed','cancelled','refunded')",
            name='ck_orders_status',
        ),
        Index('ix_orders_user_status', 'user_id', 'status'),
        Index('ix_orders_created', 'created_at'),
    )

    id = Column(Integer, primary_key=True)
    order_number = Column(String(20), unique=True, nullable=False, index=True)
    user_id = Column(
        Integer, ForeignKey('users.id', ondelete='RESTRICT'),
        nullable=False, index=True,
    )
    status = Column(String(20), nullable=False, default='pending_payment')
    total_amount = Column(Numeric(12, 2), nullable=False, default=0)

    created_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
    paid_at = Column(DateTime(timezone=True), nullable=True)
    cancelled_at = Column(DateTime(timezone=True), nullable=True)
    comment = Column(Text, nullable=True)

    items = db.relationship(
        'OrderItem', backref='order', lazy='dynamic',
        cascade='all, delete-orphan',
    )
    payments = db.relationship('Payment', backref='order', lazy='dynamic')

    def __repr__(self):
        return f'<Order {self.order_number}>'


class OrderItem(db.Model):
    """Позиция заказа (одна строка — одна картина с количеством)."""
    __tablename__ = 'order_items'
    __table_args__ = (
        UniqueConstraint(
            'order_id', 'painting_id',
            name='uq_order_items_order_painting',
        ),
        CheckConstraint("quantity > 0", name='ck_order_items_quantity'),
        CheckConstraint("unit_price >= 0", name='ck_order_items_price'),
    )

    id = Column(Integer, primary_key=True)
    order_id = Column(
        Integer, ForeignKey('orders.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    painting_id = Column(
        Integer, ForeignKey('paintings.id', ondelete='RESTRICT'),
        nullable=False, index=True,
    )
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Numeric(12, 2), nullable=False)   # снапшот цены
    line_total = Column(Numeric(12, 2), nullable=False)   # quantity * unit_price

    def __repr__(self):
        return f'<OrderItem order={self.order_id} painting={self.painting_id}>'


class Payment(db.Model):
    """Платёж (имитация). Реквизиты карты шифруются."""
    __tablename__ = 'payments'
    __table_args__ = (
        CheckConstraint("amount >= 0", name='ck_payments_amount'),
        CheckConstraint(
            "status IN ('initiated','approved','declined','refunded')",
            name='ck_payments_status',
        ),
    )

    id = Column(Integer, primary_key=True)
    order_id = Column(
        Integer, ForeignKey('orders.id', ondelete='CASCADE'),
        nullable=False, index=True,
    )
    amount = Column(Numeric(12, 2), nullable=False)
    status = Column(String(20), nullable=False, default='initiated')
    provider = Column(String(50), nullable=False, default='internal_simulation')

    # --- Шифрованные реквизиты ---
    card_number_enc = Column(EncryptedText, nullable=True)
    card_holder_enc = Column(EncryptedText, nullable=True)

    # --- Открытые поля (не секретные) ---
    card_exp_month = Column(Integer, nullable=True)
    card_exp_year = Column(Integer, nullable=True)
    card_last4 = Column(String(4), nullable=True)

    # Уникальный идентификатор транзакции (имитация)
    transaction_id = Column(String(64), unique=True, nullable=False, index=True)

    attempt_count = Column(Integer, nullable=False, default=1)
    error_code = Column(String(50), nullable=True)

    created_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
    )
    updated_at = Column(
        DateTime(timezone=True), nullable=False,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def __repr__(self):
        return f'<Payment {self.id} order={self.order_id} {self.status}>'
