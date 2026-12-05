"""
Маршруты аутентификации: регистрация, вход, выход.
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, session
from flask_login import current_user
from app.forms.auth import RegisterForm, LoginForm
from app.services.user_service import register_user, authenticate_user, logout_current_user
from app.services.cart_service import get_cart_count
from app.security.rbac import is_safe_url

bp = Blueprint('auth', __name__)


@bp.route('/auth/register', methods=['GET', 'POST'])
def register():
    """Регистрация нового клиента."""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = RegisterForm()
    if form.validate_on_submit():
        user, errors = register_user(
            username=form.username.data,
            email=form.email.data,
            password=form.password.data,
            phone=form.phone.data or None,
        )
        if user:
            flash('Регистрация успешна. Войдите в систему.', 'success')
            return redirect(url_for('auth.login'))
        for err in errors:
            flash(err, 'danger')

    return render_template('auth/register.html', form=form, cart_count=get_cart_count())


@bp.route('/auth/login', methods=['GET', 'POST'])
def login():
    """Вход в систему."""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))

    form = LoginForm()
    if form.validate_on_submit():
        user, error = authenticate_user(form.email.data, form.password.data)
        if user:
            flash(f'Добро пожаловать, {user.username}!', 'success')
            # Безопасный редирект (защита от open redirect)
            next_page = request.args.get('next')
            if next_page and is_safe_url(next_page):
                return redirect(next_page)
            return redirect(url_for('main.index'))
        flash(error, 'danger')

    return render_template('auth/login.html', form=form, cart_count=get_cart_count())


@bp.route('/auth/logout')
def logout():
    """Выход из системы."""
    logout_current_user()
    flash('Вы вышли из системы.', 'info')
    return redirect(url_for('main.index'))
