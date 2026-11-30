"""
Сервис заказов: оформление (checkout) с защитой транзакций.

Ключевое: SELECT … FOR UPDATE блокирует строки картин,
предотвращая «двойную продажу» при одновременных заказах.
"""
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from flask import session
from app.extensions import db
from app.models.catalog import Painting
from app.models.sales import Order, OrderItem
from app.models.enums import OrderStatus, PaintingStatus
from app.services.cart_service import get_cart_details, clear_cart
from app.security.audit import log_event
from app.models.enums import AuditAction


def generate_order_number():
    """Сгенерировать уникальный номер заказа (AW-YYYYMMDD-XXXX)."""
    now = datetime.now(timezone.utc)
    random_part = uuid.uuid4().hex[:4].upper()
    return f'AW-{now.strftime("%Y%m%d")}-{random_part}'


def checkout(user, comment=None):
    """
    Оформить заказ из корзины.

    Атомарная транзакция:
      1. Чтение корзины с актуальными ценами из БД
      2. Блокировка строк картин (SELECT … FOR UPDATE)
      3. Повторная проверка остатка после блокировки
      4. Создание заказа + позиций (снапшот цены)
      5. Списание остатка
      6. Очистка корзины

    Возвращает (Order, None) при успехе или (None, сообщение_об_ошибке).
    """
    items, total = get_cart_details()

    if not items:
        return None, 'Корзина пуста'

    try:
        # --- Транзакция ---
        # Шаг 1: создание заказа
        order = Order(
            order_number=generate_order_number(),
            user_id=user.id,
            status=OrderStatus.PENDING_PAYMENT.value,
            total_amount=total,
            comment=comment,
        )
        db.session.add(order)
        db.session.flush()  # получаем order.id без commit

        # Шаг 2: блокировка строк картин и создание позиций
        for item in items:
            painting = item['painting']
            qty = item['quantity']

            # SELECT … FOR UPDATE — блокировка строки
            locked = (
                db.session.query(Painting)
                .filter(Painting.id == painting.id)
                .with_for_update()
                .first()
            )

            if not locked:
                raise ValueError(f'Картина {painting.id} не найдена')

            # Повторная проверка остатка ПОСЛЕ блокировки
            if locked.stock_quantity < qty:
                raise ValueError(
                    f'Недостаточно в наличии: «{locked.title}» '
                    f'(остаток {locked.stock_quantity}, нужно {qty})'
                )

            # Снапшот цены (берётся из заблокированной строки)
            unit_price = locked.price

            order_item = OrderItem(
                order_id=order.id,
                painting_id=locked.id,
                quantity=qty,
                unit_price=unit_price,
                line_total=unit_price * qty,
            )
            db.session.add(order_item)

            # Списание остатка
            locked.stock_quantity -= qty
            if locked.stock_quantity == 0:
                locked.status = PaintingStatus.SOLD.value

        db.session.commit()

        # Очистка корзины (после успешного commit)
        clear_cart()

        log_event(
            AuditAction.ORDER_PAID,
            entity_type='order', entity_id=order.id,
            user_id=user.id,
            details={'order_number': order.order_number,
                     'total': str(total), 'items': len(items)},
        )

        return order, None

    except ValueError as exc:
        db.session.rollback()
        return None, str(exc)
    except Exception as exc:
        db.session.rollback()
        return None, f'Ошибка при оформлении заказа: {exc}'


def get_order(order_id):
    """Получить заказ по ID."""
    return db.session.get(Order, order_id)


def get_user_orders(user_id, page=1, per_page=10):
    """Заказы пользователя с пагинацией."""
    return (
        Order.query
        .filter_by(user_id=user_id)
        .order_by(Order.created_at.desc())
        .paginate(page=page, per_page=per_page, error_out=False)
    )


def cancel_order(order, cancelled_by_user):
    """
    Отмена заказа (только до оплаты).
    Возвращает остатки на склад.
    """
    if order.status != OrderStatus.PENDING_PAYMENT.value:
        return False, 'Можно отменить только неоплаченный заказ'

    try:
        # Возврат остатков
        for item in order.items:
            painting = item.painting
            painting.stock_quantity += item.quantity
            if painting.status == PaintingStatus.SOLD.value:
                painting.status = PaintingStatus.ON_SALE.value

        order.status = OrderStatus.CANCELLED.value
        order.cancelled_at = datetime.now(timezone.utc)
        db.session.commit()
        return True, 'Заказ отменён'
    except Exception as exc:
        db.session.rollback()
        return False, f'Ошибка: {exc}'
