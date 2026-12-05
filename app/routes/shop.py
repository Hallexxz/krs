"""
Маршруты магазина: корзина, оформление заказа, оплата.
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import current_user, login_required
from app.forms.shop import AddToCartForm, CartItemForm, CheckoutForm, PaymentForm
from app.services.cart_service import (
    add_to_cart, update_cart_item, remove_from_cart,
    get_cart_details, clear_cart, get_cart_count,
)
from app.services.order_service import checkout, get_order, cancel_order
from app.services.payment_service import process_payment, get_payment_for_order
from app.security.audit import log_event
from app.models.enums import AuditAction

bp = Blueprint('shop', __name__)


@bp.route('/cart')
@login_required
def cart_view():
    """Просмотр корзины."""
    items, total = get_cart_details()
    form = CartItemForm()
    return render_template(
        'shop/cart.html',
        items=items, total=total, form=form,
        cart_count=get_cart_count(),
    )


@bp.route('/cart/add', methods=['POST'])
@login_required
def cart_add():
    """Добавить в корзину."""
    form = AddToCartForm()
    if form.validate_on_submit():
        ok, msg = add_to_cart(form.painting_id.data, form.quantity.data)
        if ok:
            flash(msg, 'success')
        else:
            flash(msg, 'danger')
    else:
        flash('Ошибка формы.', 'danger')
    return redirect(request.referrer or url_for('main.catalog'))


@bp.route('/cart/update/<int:painting_id>', methods=['POST'])
@login_required
def cart_update(painting_id):
    """Изменить количество в корзине."""
    form = CartItemForm()
    if form.validate_on_submit():
        ok, msg = update_cart_item(painting_id, form.quantity.data)
        flash(msg, 'success' if ok else 'danger')
    return redirect(url_for('shop.cart_view'))


@bp.route('/cart/remove/<int:painting_id>')
@login_required
def cart_remove(painting_id):
    """Удалить из корзины."""
    ok, msg = remove_from_cart(painting_id)
    flash(msg, 'info')
    return redirect(url_for('shop.cart_view'))


@bp.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout_view():
    """Оформление заказа."""
    items, total = get_cart_details()
    if not items:
        flash('Корзина пуста.', 'info')
        return redirect(url_for('main.catalog'))

    form = CheckoutForm()
    if form.validate_on_submit():
        order, error = checkout(current_user, comment=form.comment.data)
        if order:
            flash(f'Заказ {order.order_number} оформлен. Оплатите его.', 'success')
            return redirect(url_for('shop.payment', order_id=order.id))
        flash(error, 'danger')

    return render_template(
        'shop/checkout.html',
        items=items, total=total, form=form,
        cart_count=get_cart_count(),
    )


@bp.route('/pay/<int:order_id>', methods=['GET', 'POST'])
@login_required
def payment(order_id):
    """Оплата заказа (имитация)."""
    order = get_order(order_id)
    if not order or order.user_id != current_user.id:
        flash('Заказ не найден.', 'danger')
        return redirect(url_for('cabinet.orders'))

    if order.status == 'paid':
        flash('Заказ уже оплачен.', 'info')
        return redirect(url_for('cabinet.order_detail', order_id=order.id))

    if order.status == 'cancelled':
        flash('Заказ отменён.', 'warning')
        return redirect(url_for('cabinet.orders'))

    form = PaymentForm()
    if form.validate_on_submit():
        ok, msg = process_payment(
            order,
            card_number=form.card_number.data,
            card_holder=form.card_holder.data,
            card_exp_month=form.card_exp_month.data,
            card_exp_year=form.card_exp_year.data,
        )
        if ok:
            flash(msg, 'success')
            return redirect(url_for('shop.payment_success', order_id=order.id))
        flash(msg, 'danger')

    payment = get_payment_for_order(order.id)
    return render_template(
        'shop/payment.html',
        order=order, form=form, payment=payment,
        cart_count=get_cart_count(),
    )


@bp.route('/success/<int:order_id>')
@login_required
def payment_success(order_id):
    """Страница успешной оплаты."""
    order = get_order(order_id)
    if not order or order.user_id != current_user.id:
        flash('Заказ не найден.', 'danger')
        return redirect(url_for('cabinet.orders'))
    if order.status != 'paid':
        flash('Заказ не оплачен.', 'warning')
        return redirect(url_for('shop.payment', order_id=order.id))
    return render_template(
        'shop/success.html',
        order=order,
        cart_count=get_cart_count(),
    )


@bp.route('/orders/<int:order_id>/cancel', methods=['POST'])
@login_required
def cancel(order_id):
    """Отмена заказа (только до оплаты)."""
    order = get_order(order_id)
    if not order or order.user_id != current_user.id:
        flash('Заказ не найден.', 'danger')
        return redirect(url_for('cabinet.orders'))

    ok, msg = cancel_order(order, current_user)
    flash(msg, 'success' if ok else 'danger')
    return redirect(url_for('cabinet.orders'))
