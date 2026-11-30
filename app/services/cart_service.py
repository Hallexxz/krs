"""
Сервис корзины.

Корзина хранится в подписанной Flask-сессии (cookie),
БЕЗ новой таблицы в БД. При оформлении заказа цены и остатки
перечитываются из БД — сумма из cookie никогда не используется.
"""
from flask import session
from app.extensions import db
from app.models.catalog import Painting
from app.models.enums import PaintingStatus
from decimal import Decimal

CART_KEY = 'cart'  # ключ в Flask-сессии


def get_cart():
    """
    Вернуть словарь корзины: {painting_id_str: quantity}.
    """
    return session.get(CART_KEY, {})


def add_to_cart(painting_id, quantity=1):
    """
    Добавить картину в корзину.
    Проверяет, что картина опубликована и в продаже.
    """
    painting = db.session.get(Painting, int(painting_id))
    if not painting or not painting.is_published:
        return False, 'Картина не найдена'

    if painting.status != PaintingStatus.ON_SALE.value:
        return False, 'Картина не доступна для покупки'

    if painting.stock_quantity < quantity:
        return False, f'На складе только {painting.stock_quantity} шт.'

    cart = get_cart()
    key = str(painting_id)
    current_qty = cart.get(key, 0)
    new_qty = current_qty + quantity

    if new_qty > painting.stock_quantity:
        return False, f'В корзине уже есть {current_qty} шт., на складе — {painting.stock_quantity}'

    cart[key] = new_qty
    session[CART_KEY] = cart
    session.modified = True
    return True, 'Добавлено в корзину'


def update_cart_item(painting_id, quantity):
    """Изменить количество в корзине."""
    cart = get_cart()
    key = str(painting_id)
    if key not in cart:
        return False, 'Элемент не найден в корзине'

    if quantity < 1:
        del cart[key]
    else:
        cart[key] = quantity
    session[CART_KEY] = cart
    session.modified = True
    return True, 'Корзина обновлена'


def remove_from_cart(painting_id):
    """Удалить элемент из корзины."""
    cart = get_cart()
    key = str(painting_id)
    if key in cart:
        del cart[key]
        session[CART_KEY] = cart
        session.modified = True
    return True, 'Удалено'


def clear_cart():
    """Очистить корзину."""
    session.pop(CART_KEY, None)
    session.modified = True


def get_cart_details():
    """
    Получить детали корзины с актуальными ценами из БД.
    Возвращает (items, total).
    items: список словарей {painting, quantity, unit_price, line_total}
    total: Decimal — общая сумма

    ВАЖНО: цены всегда берутся из БД, никогда из cookie.
    """
    cart = get_cart()
    if not cart:
        return [], Decimal('0.00')

    painting_ids = [int(pid) for pid in cart.keys()]
    paintings = Painting.query.filter(
        Painting.id.in_(painting_ids),
    ).all()

    items = []
    total = Decimal('0.00')

    # Соотносим с корзиной, сохраняя порядок
    painting_map = {p.id: p for p in paintings}
    for pid_str, qty in cart.items():
        pid = int(pid_str)
        painting = painting_map.get(pid)
        if painting is None:
            # Картина удалена из БД — пропускаем
            continue
        if painting.status != PaintingStatus.ON_SALE.value or not painting.is_published:
            # Картина снята с продажи — пропускаем
            continue

        unit_price = painting.price  # цена из БД!
        line_total = unit_price * qty
        total += line_total

        items.append({
            'painting': painting,
            'quantity': min(qty, painting.stock_quantity),  # не больше остатка
            'unit_price': unit_price,
            'line_total': line_total,
        })

    return items, total


def get_cart_count():
    """Количество позиций в корзине (для бейджа в навигации)."""
    return sum(get_cart().values())
