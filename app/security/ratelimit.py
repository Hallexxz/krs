"""
Защита от подбора паролей (brute-force).

Два механизма:
  1. Блокировка учётки: N неудачных попыток → блокировка на M минут
     (поля failed_login_count и locked_until в таблице users).
  2. Скользящее окно по IP: не более K попыток входа с одного IP за L минут
     (in-memory хранилище, без внешних зависимостей).

Оба срабатывания логируются в audit_logs.
"""
from collections import defaultdict, deque
from datetime import datetime, timezone, timedelta
from flask import current_app, request
from app.extensions import db
from app.security.audit import log_event
from app.models.enums import AuditAction, Severity

# In-memory хранилище попыток входа по IP
# {ip: deque([timestamp, timestamp, ...])}
_ip_attempts = defaultdict(deque)


def check_ip_rate_limit(ip=None):
    """
    Проверить, не превысил ли IP-адрес лимит попыток входа.
    Возвращает True, если попытка разрешена (и записывает её).
    Возвращает False, если лимит превышен.
    """
    if ip is None:
        ip = request.remote_addr or '0.0.0.0'

    now = datetime.now(timezone.utc)
    window_min = current_app.config.get('RATELIMIT_IP_WINDOW_MINUTES', 10)
    max_attempts = current_app.config.get('RATELIMIT_IP_MAX', 20)
    window = timedelta(minutes=window_min)

    attempts = _ip_attempts[ip]

    # Удаляем старые записи (вне окна)
    while attempts and attempts[0] < now - window:
        attempts.popleft()

    if len(attempts) >= max_attempts:
        log_event(
            AuditAction.RATE_LIMITED,
            entity_type='ip',
            entity_id=ip,
            severity=Severity.WARN,
            details={'attempts': len(attempts), 'limit': max_attempts,
                     'window_minutes': window_min},
        )
        return False

    # Записываем попытку
    attempts.append(now)
    return True


def is_account_locked(user):
    """Проверить, заблокирована ли учётка из-за неудачных попыток."""
    if user.locked_until:
        locked = user.locked_until
        if locked.tzinfo is None:
            locked = locked.replace(tzinfo=timezone.utc)
        if locked > datetime.now(timezone.utc):
            return True
    return False


def get_lockout_remaining(user):
    """Сколько секунд осталось до разблокировки (0 — не заблокирован)."""
    if user.locked_until:
        locked = user.locked_until
        if locked.tzinfo is None:
            locked = locked.replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        if locked > now:
            delta = locked - now
            return int(delta.total_seconds())
    return 0


def record_failed_login(user):
    """
    Зафиксировать неудачную попытку входа.
    Увеличивает счётчик, при достижении порога — блокирует учётку.
    Возвращает True, если учётка была заблокирована.
    """
    now = datetime.now(timezone.utc)
    max_attempts = current_app.config.get('LOCKOUT_MAX_ATTEMPTS', 5)
    lockout_min = current_app.config.get('LOCKOUT_WINDOW_MINUTES', 15)

    user.failed_login_count += 1

    if user.failed_login_count >= max_attempts:
        user.locked_until = now + timedelta(minutes=lockout_min)
        db.session.commit()
        log_event(
            AuditAction.ACCOUNT_LOCKED,
            entity_type='user',
            entity_id=user.id,
            severity=Severity.WARN,
            details={'failed_attempts': user.failed_login_count,
                     'locked_minutes': lockout_min},
            user_id=user.id,
        )
        return True

    db.session.commit()
    return False


def reset_failed_login(user):
    """Сбросить счётчик неудачных попыток (при успешном входе)."""
    if user.failed_login_count > 0 or user.locked_until is not None:
        user.failed_login_count = 0
        user.locked_until = None
        db.session.commit()


def is_ip_rate_limited(ip=None):
    """Проверить без записи: превышен ли лимит по IP."""
    if ip is None:
        ip = request.remote_addr or '0.0.0.0'

    now = datetime.now(timezone.utc)
    window_min = current_app.config.get('RATELIMIT_IP_WINDOW_MINUTES', 10)
    max_attempts = current_app.config.get('RATELIMIT_IP_MAX', 20)
    window = timedelta(minutes=window_min)

    attempts = _ip_attempts[ip]
    while attempts and attempts[0] < now - window:
        attempts.popleft()

    return len(attempts) >= max_attempts
