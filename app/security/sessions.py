"""
Управление серверными сессиями.

Сессии хранятся в БД (таблица user_sessions), в cookie — только
случайный токен. В БД хранится SHA-256 хэш токена.

Это позволяет:
  - отзывать сессии (принудительный выход);
  - отслеживать активные входы (IP, user-agent);
  - ограничивать время жизни (idle и absolute timeout);
  - отзывать все сессии пользователя при смене пароля.
"""
import hashlib
import secrets
from datetime import datetime, timezone, timedelta
from flask import session, current_app
from flask_login import current_user
from app.extensions import db
from app.models.user import User
from app.models.session import UserSession
from app.security.audit import log_event
from app.models.enums import AuditAction, Severity


def hash_token(token):
    """SHA-256 хэш токена (в БД хранится хэш, не сам токен)."""
    return hashlib.sha256(token.encode('utf-8')).hexdigest()


def create_session(user, ip_address=None, user_agent=None):
    """
    Создать новую серверную сессию для пользователя.
    Возвращает сырой токен (для записи в cookie).
    """
    token = secrets.token_urlsafe(32)
    token_h = hash_token(token)

    now = datetime.now(timezone.utc)
    absolute = current_app.config.get('SESSION_ABSOLUTE_LIFETIME', timedelta(hours=24))

    sess = UserSession(
        user_id=user.id,
        token_hash=token_h,
        ip_address=ip_address,
        user_agent=str(user_agent)[:512] if user_agent else None,
        created_at=now,
        expires_at=now + absolute,
        last_seen_at=now,
    )
    db.session.add(sess)
    db.session.commit()

    # Записываем токен в Flask-сессию (signed cookie)
    session['session_token'] = token
    session['session_user_id'] = user.id

    return token


def revoke_session(token):
    """Отозвать сессию по токену (при выходе)."""
    if not token:
        return
    token_h = hash_token(token)
    sess = UserSession.query.filter_by(token_hash=token_h).first()
    if sess and sess.revoked_at is None:
        sess.revoked_at = datetime.now(timezone.utc)
        db.session.commit()


def revoke_all_user_sessions(user_id, except_token=None):
    """
    Отозвать все активные сессии пользователя.
    except_token — токен текущей сессии (не отзывается).
    """
    except_hash = hash_token(except_token) if except_token else None
    now = datetime.now(timezone.utc)
    sessions = UserSession.query.filter_by(user_id=user_id, revoked_at=None).all()
    count = 0
    for s in sessions:
        if except_hash and s.token_hash == except_hash:
            continue
        s.revoked_at = now
        count += 1
    if count > 0:
        db.session.commit()
    return count


def cleanup_expired_sessions():
    """Отметить истёкшие сессии как отозванные (фоновая очистка)."""
    now = datetime.now(timezone.utc)
    expired = UserSession.query.filter(
        UserSession.revoked_at.is_(None),
        UserSession.expires_at < now,
    ).all()
    for s in expired:
        s.revoked_at = now
    if expired:
        db.session.commit()
    return len(expired)


def setup_login_manager(lm):
    """
    Регистрирует callback user_loader для Flask-Login.

    Вызывается из create_app(). Проверяет не только пользователя,
    но и серверную сессию: токен, срок действия, отзыв, idle-timeout.
    """
    @lm.user_loader
    def load_user(user_id):
        try:
            uid = int(user_id)
        except (TypeError, ValueError):
            return None

        user = db.session.get(User, uid)
        if user is None or not user.is_active:
            return None

        # Проверяем серверную сессию
        token = session.get('session_token')
        if not token:
            return None

        token_h = hash_token(token)
        sess = UserSession.query.filter_by(token_hash=token_h).first()

        if sess is None or not sess.is_valid():
            # Сессия отозвана или истекла — выходим
            session.pop('session_token', None)
            session.pop('session_user_id', None)
            return None

        # Проверяем idle-timeout (бездействие)
        now = datetime.now(timezone.utc)
        idle = current_app.config.get('PERMANENT_SESSION_LIFETIME', timedelta(minutes=30))
        if sess.last_seen_at:
            last_seen = sess.last_seen_at
            if last_seen.tzinfo is None:
                last_seen = last_seen.replace(tzinfo=timezone.utc)
            if (now - last_seen) > idle:
                sess.revoked_at = now
                db.session.commit()
                session.pop('session_token', None)
                session.pop('session_user_id', None)
                return None

        # Обновляем время последней активности
        sess.last_seen_at = now
        db.session.commit()

        return user
