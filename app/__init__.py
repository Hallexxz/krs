"""
Фабрика приложения (application factory).

create_app() — единая точка создания Flask-приложения.
Используется в run.py, в скриптах (init_db, seed_db, ...) и в тестах.

Порядок инициализации:
  1. Конфигурация из .env (fail-fast через validate_config)
  2. Расширения (db, bcrypt, login_manager, csrf)
  3. Шифрование (Fernet)
  4. Модели + user_loader
  5. Blueprint'ы, error handlers, шаблонные фильтры
"""
import logging
from datetime import datetime
from flask import Flask, render_template
from werkzeug.exceptions import HTTPException

from app.config import Config, TestConfig, validate_config
from app.extensions import db, bcrypt, login_manager, csrf
from app.security.crypto import init_crypto


def create_app(config_class=Config):
    """
    Создать и настроить Flask-приложение.

    :param config_class: Config (продакшен) или TestConfig (тесты)
    """
    app = Flask(__name__)
    app.config.from_object(config_class)

    # fail-fast: проверка обязательных переменных .env (в тестах — пропускается)
    if not app.config.get('TESTING'):
        validate_config()

    # Инициализация расширений
    db.init_app(app)
    bcrypt.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    init_crypto(app)

    # Логирование
    logging.basicConfig(
        level=logging.INFO if app.config.get('DEBUG') else logging.WARNING,
        format='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
    )

    # Регистрация моделей и user_loader
    with app.app_context():
        from app import models  # noqa: F401
        from app.security.sessions import setup_login_manager
        setup_login_manager(login_manager)

    # --- Blueprint'ы (этап D) ---
    from app.routes.main import bp as main_bp
    from app.routes.auth import bp as auth_bp
    from app.routes.cabinet import bp as cabinet_bp
    from app.routes.shop import bp as shop_bp
    from app.routes.staff import bp as staff_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(cabinet_bp)
    app.register_blueprint(shop_bp)
    app.register_blueprint(staff_bp)

    # --- Шаблонные фильтры ---
    @app.template_filter('format_price')
    def format_price(value):
        """Форматирование цены: 5000.00 → '5 000 ₽'."""
        if value is None:
            return '—'
        try:
            return f'{int(value):,} ₽'.replace(',', ' ')
        except (TypeError, ValueError):
            return str(value)

    @app.template_filter('format_date')
    def format_date(value):
        """Форматирование даты: ISO → '19.12.2026 14:30'."""
        if value is None:
            return '—'
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(value.replace('Z', '+00:00'))
            except ValueError:
                return value
        try:
            return value.strftime('%d.%m.%Y %H:%M')
        except (AttributeError, ValueError):
            return str(value)

    @app.template_filter('status_label')
    def status_label(value):
        """Человекочитаемый статус."""
        labels = {
            'on_sale': 'В продаже',
            'draft': 'Черновик',
            'reserved': 'Забронирована',
            'sold': 'Продана',
            'archived': 'В архиве',
            'pending_payment': 'Ожидает оплаты',
            'paid': 'Оплачен',
            'processing': 'В обработке',
            'completed': 'Завершён',
            'cancelled': 'Отменён',
            'refunded': 'Возврат',
            'enrolled': 'Записан',
            'waitlist': 'Лист ожидания',
            'attended': 'Посетил',
            'no_show': 'Не пришёл',
            'planned': 'Запланирован',
            'in_progress': 'Идёт',
        }
        return labels.get(value, value)

    # --- Контекстный процессор: cart_count для всех шаблонов ---
    @app.context_processor
    def inject_cart_count():
        try:
            from app.services.cart_service import get_cart_count
            return {'cart_count': get_cart_count()}
        except Exception:
            return {'cart_count': 0}

    # --- CSRF-токен для meta-тега и plain-HTML форм ---
    @app.context_processor
    def inject_csrf_token():
        try:
            from flask_wtf.csrf import generate_csrf
            return {'csrf_meta_token': generate_csrf()}
        except Exception:
            return {'csrf_meta_token': ''}

    # --- Error handlers ---
    @app.errorhandler(400)
    def bad_request(e):
        return render_template('errors/400.html'), 400

    @app.errorhandler(403)
    def forbidden(e):
        description = getattr(e, 'description', None) or 'Доступ запрещён'
        return render_template('errors/403.html', message=description), 403

    @app.errorhandler(404)
    def not_found(e):
        return render_template('errors/404.html'), 404

    @app.errorhandler(500)
    def server_error(e):
        return render_template('errors/500.html'), 500

    # --- CSRF error handler (этап F) ---
    from flask_wtf.csrf import CSRFError

    @app.errorhandler(CSRFError)
    def csrf_error(e):
        from app.security.audit import log_event
        from app.models.enums import AuditAction, Severity
        log_event(
            AuditAction.CSRF_BLOCK,
            entity_type='request',
            severity=Severity.WARN,
            details={'reason': str(e.description)},
        )
        return render_template('errors/400.html'), 400

    return app
