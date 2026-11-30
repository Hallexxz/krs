"""
Сервис пользователей: регистрация, аутентификация, профиль.

Все операции с паролями идут через passwords.py (bcrypt).
Все значимые события записываются в журнал аудита.
"""
from datetime import datetime, timezone
from flask import request
from flask_login import login_user, logout_user
from app.extensions import db
from app.models.user import User
from app.security.passwords import hash_password, check_password, validate_password
from app.security.sessions import create_session, revoke_session, revoke_all_user_sessions
from app.security.ratelimit import (
    check_ip_rate_limit, is_account_locked, record_failed_login,
    reset_failed_login,
)
from app.security.audit import log_event
from app.models.enums import AuditAction, Severity, UserRole


def register_user(username, email, password, phone=None):
    """
    Регистрация нового клиента.
    Возвращает (User, None) при успехе или (None, [ошибки]) при неудаче.
    """
    errors = []

    # Проверка уникальности
    if User.query.filter_by(username=username).first():
        errors.append('Имя пользователя уже занято')
    if User.query.filter_by(email=email).first():
        errors.append('Email уже зарегистрирован')

    # Политика пароля
    pw_errors = validate_password(password)
    errors.extend(pw_errors)

    if errors:
        return None, errors

    # Создание пользователя
    user = User(
        username=username,
        email=email,
        password_hash=hash_password(password),
        role=UserRole.CLIENT.value,
        is_active=True,
    )

    # Телефон — шифруется «на лету» через EncryptedText
    if phone:
        user.phone_enc = phone
        import re
        digits = re.sub(r'\D', '', phone)
        user.phone_tail = digits[-4:] if len(digits) >= 4 else digits

    db.session.add(user)
    db.session.commit()

    log_event(
        AuditAction.LOGIN_OK,
        entity_type='user', entity_id=user.id,
        details={'action': 'register', 'username': username},
    )

    return user, None


def authenticate_user(email, password):
    """
    Аутентификация: проверка пароля + защита от перебора.
    Возвращает (User, None) при успехе или (None, сообщение_об_ошибке).
    """
    ip = request.remote_addr or '0.0.0.0'

    # 1. Проверка лимита по IP
    if not check_ip_rate_limit(ip):
        return None, 'Слишком много попыток входа с вашего IP. Попробуйте позже.'

    # 2. Поиск пользователя
    user = User.query.filter_by(email=email).first()
    if user is None:
        log_event(
            AuditAction.LOGIN_FAIL,
            entity_type='user', entity_id=email,
            severity=Severity.WARN,
            details={'reason': 'user_not_found', 'ip': ip},
        )
        return None, 'Неверный email или пароль'

    # 3. Проверка блокировки учётки
    if is_account_locked(user):
        log_event(
            AuditAction.LOGIN_FAIL,
            entity_type='user', entity_id=user.id,
            severity=Severity.WARN,
            details={'reason': 'account_locked', 'ip': ip},
        )
        return None, 'Учётная запись заблокирована из-за множественных неудачных попыток. Попробуйте позже.'

    # 4. Проверка активности
    if not user.is_active:
        log_event(
            AuditAction.LOGIN_FAIL,
            entity_type='user', entity_id=user.id,
            severity=Severity.WARN,
            details={'reason': 'account_disabled', 'ip': ip},
        )
        return None, 'Учётная запись отключена. Обратитесь к администратору.'

    # 5. Проверка пароля (constant-time через bcrypt)
    if not check_password(password, user.password_hash):
        locked = record_failed_login(user)
        log_event(
            AuditAction.LOGIN_FAIL,
            entity_type='user', entity_id=user.id,
            severity=Severity.WARN,
            details={'reason': 'wrong_password', 'ip': ip,
                     'attempt': user.failed_login_count},
        )
        if locked:
            return None, 'Учётная запись заблокирована на 15 минут из-за 5 неудачных попыток.'
        return None, 'Неверный email или пароль'

    # 6. Успех — сброс счётчика, создание сессии
    reset_failed_login(user)
    user.last_login_at = datetime.now(timezone.utc)
    db.session.commit()

    # session.clear() — защита от session fixation
    from flask import session
    session.clear()

    # Создание серверной сессии
    token = create_session(user, ip_address=ip, user_agent=str(request.user_agent))

    # Flask-Login: вход
    login_user(user)

    log_event(
        AuditAction.LOGIN_OK,
        entity_type='user', entity_id=user.id,
        details={'ip': ip},
    )

    return user, None


def logout_current_user():
    """Выход: отзыв сессии + Flask-Login logout."""
    from flask import session
    from flask_login import current_user

    token = session.get('session_token')
    if token:
        revoke_session(token)

    if current_user.is_authenticated:
        log_event(
            AuditAction.LOGOUT,
            entity_type='user', entity_id=current_user.id,
        )

    logout_user()
    session.clear()


def update_profile(user, phone=None, document_type=None, document_number=None):
    """
    Обновление профиля. Телефон и документ шифруются «на лету».
    """
    if phone:
        user.phone_enc = phone
        import re
        digits = re.sub(r'\D', '', phone)
        user.phone_tail = digits[-4:] if len(digits) >= 4 else digits
    else:
        user.phone_enc = None
        user.phone_tail = None

    if document_type and document_number:
        user.document_type = document_type
        user.document_number_enc = document_number
    elif not document_number:
        user.document_type = None
        user.document_number_enc = None

    db.session.commit()


def change_password(user, current_password, new_password):
    """
    Смена пароля. Требует текущий пароль.
    При смене — отзыв всех других сессий.
    Возвращает (True, None) или (False, [ошибки]).
    """
    if not check_password(current_password, user.password_hash):
        return False, ['Текущий пароль неверный']

    errors = validate_password(new_password)
    if errors:
        return False, errors

    user.password_hash = hash_password(new_password)
    db.session.commit()

    # Отзыв всех других сессий (кроме текущей)
    from flask import session
    current_token = session.get('session_token')
    revoke_all_user_sessions(user.id, except_token=current_token)

    log_event(
        AuditAction.PASSWORD_CHANGED,
        entity_type='user', entity_id=user.id,
    )

    return True, None
