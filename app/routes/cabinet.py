"""
Маршруты личного кабинета: профиль, заказы, записи, смена пароля.
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import current_user, login_required
from app.forms.profile import ProfileForm, PasswordChangeForm
from app.services.user_service import update_profile, change_password
from app.services.order_service import get_user_orders, get_order
from app.services.enrollment_service import get_user_enrollments
from app.services.cart_service import get_cart_count
from app.security.rbac import is_safe_url

bp = Blueprint('cabinet', __name__)


@bp.route('/cabinet')
@login_required
def index():
    """Главная личного кабинета: сводка."""
    orders = get_user_orders(current_user.id, page=1, per_page=5)
    enrollments = get_user_enrollments(current_user.id)
    return render_template(
        'cabinet/index.html',
        orders=orders, enrollments=enrollments,
        cart_count=get_cart_count(),
    )


@bp.route('/cabinet/orders')
@login_required
def orders():
    """Все заказы пользователя."""
    page = request.args.get('page', 1, type=int)
    orders = get_user_orders(current_user.id, page=page, per_page=10)
    return render_template(
        'cabinet/orders.html',
        orders=orders,
        cart_count=get_cart_count(),
    )


@bp.route('/cabinet/orders/<int:order_id>')
@login_required
def order_detail(order_id):
    """Детали заказа (только свой)."""
    order = get_order(order_id)
    if not order or order.user_id != current_user.id:
        if not current_user.is_admin():
            flash('Заказ не найден.', 'danger')
            return redirect(url_for('cabinet.orders'))
    return render_template(
        'cabinet/order_detail.html',
        order=order,
        cart_count=get_cart_count(),
    )


@bp.route('/cabinet/enrollments')
@login_required
def enrollments():
    """Записи на мастер-классы."""
    enrollments = get_user_enrollments(current_user.id)
    return render_template(
        'cabinet/enrollments.html',
        enrollments=enrollments,
        cart_count=get_cart_count(),
    )


@bp.route('/cabinet/profile', methods=['GET', 'POST'])
@login_required
def profile():
    """Редактирование профиля."""
    form = ProfileForm()
    if form.validate_on_submit():
        update_profile(
            current_user,
            phone=form.phone.data or None,
            document_type=form.document_type.data or None,
            document_number=form.document_number.data or None,
        )
        flash('Профиль обновлён.', 'success')
        return redirect(url_for('cabinet.profile'))
    elif request.method == 'GET':
        form.document_type.data = current_user.document_type or ''

    return render_template(
        'cabinet/profile.html',
        form=form,
        cart_count=get_cart_count(),
    )


@bp.route('/cabinet/password', methods=['GET', 'POST'])
@login_required
def password():
    """Смена пароля."""
    form = PasswordChangeForm()
    if form.validate_on_submit():
        ok, errors = change_password(
            current_user,
            form.current_password.data,
            form.new_password.data,
        )
        if ok:
            flash('Пароль изменён. Все другие сессии отозваны.', 'success')
            return redirect(url_for('cabinet.index'))
        for err in errors:
            flash(err, 'danger')
    return render_template(
        'cabinet/password.html',
        form=form,
        cart_count=get_cart_count(),
    )
