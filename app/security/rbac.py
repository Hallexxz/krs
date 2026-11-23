"""
Контроль доступа на основе ролей (RBAC).

Декораторы:
  @login_required         — только для вошедших (из Flask-Login)
  @roles_required('admin') — только для указанных ролей
  @admin_required         — только для администратора
  @staff_required         — для сотрудника и администратора
  @owner_or_admin(check)  — для владельца ресурса или администратора

При отказе — 403 + запись в журнал аудита (ACCESS_DENIED).

Также: is_safe_url(target) — защита от open redirect.
"""
from functools import wraps
from flask import abort, request
from flask_login import current_user, login_required

from app.models.enums import UserRole, AuditAction, Severity
from app.security.audit import log_event


_ROLE_LABELS = {
    'admin': 'администратора',
    'employee': 'сотрудника',
    'client': 'клиента',
}


def roles_required(*roles):
    """
    Декоратор: разрешает доступ только пользователям с указанными ролями.

    Пример:
        @roles_required(UserRole.EMPLOYEE, UserRole.ADMIN)
        def publish_painting():
            ...
    """
    role_values = [r.value if isinstance(r, UserRole) else r for r in roles]

    def decorator(f):
        @wraps(f)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in role_values:
                labels = ' или '.join(_ROLE_LABELS.get(r, r) for r in role_values)
                msg = f'Недостаточно прав. Требуется роль: {labels}.'
                log_event(
                    AuditAction.ACCESS_DENIED,
                    entity_type='route',
                    entity_id=request.path,
                    severity=Severity.WARN,
                    details={
                        'required_roles': role_values,
                        'actual_role': current_user.role,
                    },
                )
                abort(403, description=msg)
            return f(*args, **kwargs)
        return wrapped
    return decorator


def admin_required(f):
    """Декоратор: только для администратора."""
    return roles_required(UserRole.ADMIN)(f)


def staff_required(f):
    """Декоратор: для сотрудника и администратора."""
    return roles_required(UserRole.EMPLOYEE, UserRole.ADMIN)(f)


def owner_or_admin(owner_check):
    """
    Декоратор: доступ для владельца ресурса или администратора.

    owner_check — функция, принимающая **kwargs (параметры маршрута)
    и возвращающая user_id владельца ресурса.

    Пример:
        @owner_or_admin(lambda order_id: Order.query.get_or_404(order_id).user_id)
        def view_order(order_id):
            ...
    """
    def decorator(f):
        @wraps(f)
        @login_required
        def wrapped(*args, **kwargs):
            try:
                resource_user_id = owner_check(**kwargs)
            except Exception:
                # Ресурс не найден → 404 (не раскрываем существование)
                abort(404)

            if current_user.is_admin() or current_user.id == resource_user_id:
                return f(*args, **kwargs)

            log_event(
                AuditAction.ACCESS_DENIED,
                entity_type='route',
                entity_id=request.path,
                severity=Severity.WARN,
                details={
                    'reason': 'not_owner',
                    'resource_user_id': resource_user_id,
                    'attempted_by': current_user.id,
                },
            )
            abort(403, description='Недостаточно прав. Этот ресурс принадлежит другому пользователю.')
        return wrapped
    return decorator


def is_safe_url(target):
    """
    Проверка, что URL безопасен для редиректа.
    Защита от open redirect: принимаются только относительные пути.

    Безопасно: /cabinet, /catalog?style=oil
    Опасно:  http://evil.example, //evil.example, javascript:alert(1)
    """
    if not target:
        return False
    # Только относительные пути (начинаются с /, но не с //)
    if target.startswith('/') and not target.startswith('//'):
        return True
    return False
