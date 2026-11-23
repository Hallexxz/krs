"""
Журнал аудита — единая функция log_event().

Все значимые события безопасности записываются через эту функцию:
  - вход/выход, неудачные попытки входа, блокировки
  - отказы доступа (403), блокировки CSRF
  - изменение пароля, смена роли, блокировка пользователя
  - расшифровка ПДн, оплата заказа, отмена записи и т.д.

Принцип: функция НИКОГДА не вызывает исключений.
Если БД недоступна — событие просто не записывается.
"""
from datetime import datetime, timezone
from flask import request, has_request_context
from flask_login import current_user
from app.extensions import db
from app.models.audit import AuditLog
from app.models.enums import AuditAction, Severity


def log_event(
    action,
    entity_type=None,
    entity_id=None,
    severity=Severity.INFO,
    details=None,
    user_id=None,
    ip_address=None,
    user_agent=None,
):
    """
    Записать событие в журнал аудита.

    :param action:    значение из AuditAction (или строка)
    :param entity_type: тип сущности ('painting', 'order', 'route', ...)
    :param entity_id:   идентификатор сущности
    :param severity:    из Severity (INFO / WARN / ERROR)
    :param details:     словарь с дополнительными данными (сохраняется как JSONB)
    :param user_id:     ID пользователя (если None — берётся из current_user)
    :param ip_address:  IP (если None — берётся из request)
    :param user_agent:  User-Agent (если None — берётся из request)
    """
    try:
        # --- Определяем user_id ---
        uid = user_id
        if uid is None and has_request_context() and current_user.is_authenticated:
            uid = current_user.id

        # --- Определяем IP и User-Agent ---
        ip = ip_address
        ua = user_agent
        if has_request_context():
            if ip is None:
                ip = request.remote_addr or '0.0.0.0'
            if ua is None:
                ua = str(request.user_agent)[:512] if request.user_agent else None

        # --- Нормализуем значения ---
        action_str = action.value if isinstance(action, AuditAction) else str(action)
        severity_str = (
            severity.value if isinstance(severity, Severity) else str(severity)
        )

        # --- Создаём запись ---
        log_entry = AuditLog(
            user_id=uid,
            action=action_str,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            ip_address=ip,
            user_agent=ua,
            details=details,
            severity=severity_str,
        )

        db.session.add(log_entry)
        db.session.commit()

    except Exception:
        # Журнал аудита НИКОГДА не должен ломать приложение
        try:
            db.session.rollback()
        except Exception:
            pass
