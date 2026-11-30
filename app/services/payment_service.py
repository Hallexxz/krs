"""
Сервис оплаты (имитация).

Реквизиты карты шифруются Fernet перед сохранением в БД.
Открыто хранится только card_last4 (для аналитики и отображения).

«Ответ платёжной системы» детерминирован:
  - карты, оканчивающиеся на 0000 → DECLINED (для демонстрации отказа)
  - все остальные → APPROVED
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from app.extensions import db
from app.models.sales import Order, Payment
from app.models.enums import OrderStatus, PaymentStatus
from app.security.crypto import mask_card
from app.security.audit import log_event
from app.models.enums import AuditAction, Severity


def process_payment(order, card_number, card_holder, card_exp_month, card_exp_year):
    """
    Обработать платёж (имитация).

    Возвращает (True, 'сообщение') при успехе
    или (False, 'сообщение') при отказе.
    """
    # Очищаем номер карты от пробелов и дефисов
    clean_number = card_number.replace(' ', '').replace('-', '')

    # Базовая проверка
    if not clean_number.isdigit() or len(clean_number) < 13:
        return False, 'Неверный номер карты'

    # Создание записи платежа
    payment = Payment(
        order_id=order.id,
        amount=order.total_amount,
        status=PaymentStatus.INITIATED.value,
        provider='internal_simulation',
        # Шифрование «на лету» через EncryptedText
        card_number_enc=clean_number,
        card_holder_enc=card_holder,
        card_exp_month=card_exp_month,
        card_exp_year=card_exp_year,
        card_last4=clean_number[-4:],
        transaction_id=str(uuid.uuid4()),
    )
    db.session.add(payment)
    db.session.flush()

    # Детерминированное «решение платёжной системы»
    if clean_number.endswith('0000'):
        # Отказ
        payment.status = PaymentStatus.DECLINED.value
        payment.error_code = 'CARD_DECLINED'
        db.session.commit()

        log_event(
            AuditAction.PAYMENT_DECLINED,
            entity_type='order', entity_id=order.id,
            severity=Severity.WARN,
            details={'transaction_id': payment.transaction_id,
                     'card_last4': payment.card_last4,
                     'reason': 'declined_by_simulator'},
        )
        return False, 'Платёж отклонён. Попробуйте другую карту.'

    # Успех
    payment.status = PaymentStatus.APPROVED.value
    order.status = OrderStatus.PAID.value
    order.paid_at = datetime.now(timezone.utc)
    db.session.commit()

    log_event(
        AuditAction.ORDER_PAID,
        entity_type='order', entity_id=order.id,
        details={'transaction_id': payment.transaction_id,
                 'amount': str(payment.amount),
                 'card_last4': payment.card_last4},
    )

    return True, 'Платёж успешно проведён.'


def get_payment_for_order(order_id):
    """Получить платёж по заказу."""
    return Payment.query.filter_by(order_id=order_id).first()


def get_masked_card(payment):
    """Маскированный номер карты для отображения."""
    return f'**** **** **** {payment.card_last4}' if payment.card_last4 else None
