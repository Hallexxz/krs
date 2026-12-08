#!/usr/bin/env python
"""
Верификация этапа B — слой безопасности.

Проверяет:
  1. Импорт всех модулей безопасности
  2. Хеширование паролей (bcrypt): хеш, проверка, разные соли
  3. Политика паролей: короткий, без цифр, частый, корректный
  4. Хеширование токенов (SHA-256)
  5. Защита от перебора по IP (скользящее окно)
  6. Блокировка учётки после N неудачных попыток
  7. is_safe_url (защита от open redirect)
  8. Журнал аудита (создание таблиц в SQLite + запись)
  9. Создание и отзыв сессий
 10. user_loader (загрузка пользователя по валидной/невалидной сессии)

Запуск:
    python scripts/verify_stageB.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    results = []

    # --- 1. Импорт модулей безопасности ---
    try:
        from app.security.audit import log_event
        from app.security.passwords import (
            hash_password, check_password, validate_password, is_common_password,
        )
        from app.security.sessions import (
            hash_token, create_session, revoke_session,
            revoke_all_user_sessions, setup_login_manager,
        )
        from app.security.ratelimit import (
            check_ip_rate_limit, is_account_locked,
            record_failed_login, reset_failed_login,
        )
        from app.security.rbac import (
            roles_required, admin_required, staff_required,
            owner_or_admin, is_safe_url,
        )
        results.append(('[OK]', 'Импорт всех модулей безопасности'))
    except Exception as exc:
        results.append(('[FAIL]', f'Импорт модулей: {exc}'))
        print_results(results)
        sys.exit(1)

    # Создаём тестовое приложение (SQLite in-memory, без PostgreSQL)
    from app import create_app, TestConfig
    from app.extensions import db

    app = create_app(TestConfig)

    # --- 2. Хеширование паролей ---
    try:
        with app.app_context():
            pw = 'SecurePass2026'
            h = hash_password(pw)
            assert h.startswith('$2b$'), f'Хеш не начинается с $2b$: {h[:10]}'
            assert len(h) == 60, f'Длина хеша {len(h)}, ожидалось 60'
            assert check_password(pw, h), 'Проверка правильного пароля не удалась'
            assert not check_password('WrongPass', h), 'Проверка неверного пароля дала True'
            # Разные соли
            h2 = hash_password(pw)
            assert h != h2, 'Два хеша одинакового пароля совпадают (соль не работает)'
            results.append(('[OK]', 'Bcrypt: хеш $2b$, 60 символов, разные соли, check_password'))
    except Exception as exc:
        results.append(('[FAIL]', f'Хеширование: {exc}'))

    # --- 3. Политика паролей ---
    try:
        with app.app_context():
            short_errs = validate_password('Ab1')
            assert any('не менее 8' in e for e in short_errs), f'Короткий пароль не пойман: {short_errs}'

            no_digits_errs = validate_password('abcdefgh')
            assert any('цифр' in e for e in no_digits_errs), f'Нет цифр не пойман: {no_digits_errs}'

            no_alpha_errs = validate_password('12345678')
            assert any('букв' in e for e in no_alpha_errs), f'Нет букв не пойман: {no_alpha_errs}'

            common_errs = validate_password('password1')
            assert any('часто' in e for e in common_errs), f'Частый пароль не пойман: {common_errs}'

            good_errs = validate_password('SecurePass2026')
            assert len(good_errs) == 0, f'Хороший пароль отклонён: {good_errs}'
            results.append(('[OK]', 'Политика паролей: длина, сложность, чёрный список'))
    except Exception as exc:
        results.append(('[FAIL]', f'Политика паролей: {exc}'))

    # --- 4. Хеширование токенов ---
    try:
        t1 = 'abc123token'
        t2 = 'different_token'
        h1 = hash_token(t1)
        h2 = hash_token(t2)
        assert h1 == hash_token(t1), 'Одинаковые токены дают разные хеши'
        assert h1 != h2, 'Разные токены дают одинаковые хеши'
        assert len(h1) == 64, f'Длина SHA-256 хеша {len(h1)}, ожидалось 64'
        results.append(('[OK]', 'SHA-256 хеширование токенов сессий'))
    except Exception as exc:
        results.append(('[FAIL]', f'Хеш токенов: {exc}'))

    # --- 5. Защита от перебора по IP ---
    try:
        with app.app_context():
            from app.security.ratelimit import _ip_attempts
            _ip_attempts.clear()
            # Config: RATELIMIT_IP_MAX=20, RATELIMIT_IP_WINDOW_MINUTES=10
            ip = '192.168.1.100'
            allowed = 0
            blocked = 0
            for i in range(25):
                if check_ip_rate_limit(ip):
                    allowed += 1
                else:
                    blocked += 1
            assert allowed == 20, f'Разрешено {allowed}, ожидалось 20'
            assert blocked == 5, f'Заблокировано {blocked}, ожидалось 5'
            results.append(('[OK]', f'IP rate-limit: {allowed} разрешено, {blocked} заблокировано (лимит 20)'))
    except Exception as exc:
        results.append(('[FAIL]', f'IP rate-limit: {exc}'))

    # --- 6. Блокировка учётки ---
    try:
        with app.app_context():
            from app.models.user import User
            db.drop_all()
            db.create_all()

            user = User(
                username='testuser', email='test@test.local',
                password_hash='$2b$12$fake', role='client',
            )
            db.session.add(user)
            db.session.commit()

            # 5 неудачных попыток → блокировка
            locked = False
            for i in range(5):
                locked = record_failed_login(user)
            assert locked, 'Учётка не заблокирована после 5 попыток'
            assert is_account_locked(user), 'is_account_locked() вернул False после блокировки'

            # Сброс
            reset_failed_login(user)
            assert not is_account_locked(user), 'Учётка всё ещё заблокирована после сброса'
            assert user.failed_login_count == 0, 'Счётчик не сброшен'
            results.append(('[OK]', 'Блокировка: 5 попыток → блок → сброс'))
    except Exception as exc:
        results.append(('[FAIL]', f'Блокировка учётки: {exc}'))

    # --- 7. is_safe_url ---
    try:
        with app.test_request_context('/'):
            assert is_safe_url('/cabinet'), 'Относительный путь отклонён'
            assert is_safe_url('/catalog?style=oil'), 'Путь с параметром отклонён'
            assert not is_safe_url('http://evil.example'), 'Абсолютный URL принят'
            assert not is_safe_url('//evil.example'), 'Protocol-relative URL принят'
            assert not is_safe_url(''), 'Пустой URL принят'
            assert not is_safe_url(None), 'None принят'
            results.append(('[OK]', 'is_safe_url: относительные пути OK, абсолютные блокируются'))
    except Exception as exc:
        results.append(('[FAIL]', f'is_safe_url: {exc}'))

    # --- 8. Журнал аудита ---
    try:
        with app.app_context():
            from app.models.enums import AuditAction, Severity
            from app.models.audit import AuditLog

            db.drop_all()
            db.create_all()
            log_event(
                AuditAction.LOGIN_OK,
                entity_type='user', entity_id=42,
                severity=Severity.INFO,
                details={'method': 'password'},
            )
            count = AuditLog.query.count()
            assert count >= 1, f'Записей в аудите: {count}'
            log = AuditLog.query.first()
            assert log.action == 'LOGIN_OK', f'Действие: {log.action}'
            results.append(('[OK]', f'Журнал аудита: запись создана (action={log.action})'))
    except Exception as exc:
        results.append(('[FAIL]', f'Журнал аудита: {exc}'))

    # --- 9. Сессии ---
    try:
        with app.app_context():
            from app.models.user import User
            from app.models.session import UserSession

            db.drop_all()
            db.create_all()

            user = User(
                username='session_test', email='sess@test.local',
                password_hash='$2b$12$fake', role='client',
            )
            db.session.add(user)
            db.session.commit()

            # Создание сессии (нужен request context для flask.session)
            with app.test_request_context('/', method='POST'):
                token = create_session(user, ip_address='127.0.0.1', user_agent='TestAgent')
                assert token, 'Токен пустой'
                assert len(token) > 20, f'Токен короткий: {len(token)}'

                # Проверка: сессия в БД
                from app.security.sessions import hash_token
                token_h = hash_token(token)
                sess = UserSession.query.filter_by(token_hash=token_h).first()
                assert sess is not None, 'Сессия не найдена в БД'
                assert sess.is_valid(), 'Сессия невалидна'
                assert sess.ip_address == '127.0.0.1', f'IP: {sess.ip_address}'

                # Отзыв
                revoke_session(token)
                db.session.refresh(sess)
                assert sess.revoked_at is not None, 'Сессия не отозвана'
                assert not sess.is_valid(), 'Отозванная сессия валидна'

                # Отзыв всех
                token2 = create_session(user, ip_address='127.0.0.1')
                token3 = create_session(user, ip_address='127.0.0.2')
                count = revoke_all_user_sessions(user.id)
                assert count >= 2, f'Отозвано {count}, ожидалось ≥2'
            results.append(('[OK]', 'Сессии: создание, отзыв одной, отзыв всех'))
    except Exception as exc:
        results.append(('[FAIL]', f'Сессии: {exc}'))

    # --- 10. user_loader ---
    try:
        with app.app_context():
            from flask import session as flask_session

            db.drop_all()
            db.create_all()

            from app.models.user import User
            user = User(
                username='loader_test', email='loader@test.local',
                password_hash='$2b$12$fake', role='client',
            )
            db.session.add(user)
            db.session.commit()

            from app.extensions import login_manager
            loader = login_manager._user_callback

            # Без сессии → None
            with app.test_request_context('/'):
                flask_session.clear()
                result = loader(str(user.id))
                assert result is None, 'Загружен без токена сессии'

            # С валидной сессией → пользователь
            with app.test_request_context('/'):
                flask_session.clear()
                token = create_session(user, ip_address='127.0.0.1')

                # Пошаговая диагностика load_user
                from app.models.user import User as U2
                from app.models.session import UserSession as US2
                from app.security.sessions import hash_token as ht2
                from flask import session as s2

                uid = int(user.id)
                u2 = db.session.get(U2, uid)
                assert u2 is not None and u2.is_active, 'шаг1: пользователь'

                t2 = s2.get('session_token')
                assert t2 == token, f'шаг2: token {t2[:8]} != {token[:8]}'

                th2 = ht2(t2)
                sess2 = US2.query.filter_by(token_hash=th2).first()
                assert sess2 is not None, 'шаг3: сессия не найдена'
                assert sess2.is_valid(), 'шаг3: сессия невалидна'

                # idle check
                from datetime import datetime as dt2, timezone as tz2
                now2 = dt2.now(tz2.utc)
                idle2 = app.config.get('PERMANENT_SESSION_LIFETIME')
                ls2 = sess2.last_seen_at
                if ls2.tzinfo is None:
                    ls2 = ls2.replace(tzinfo=tz2.utc)
                diff2 = now2 - ls2
                assert diff2 < idle2, f'шаг4: idle {diff2} > {idle2}'

                # Теперь вызываем loader
                result = loader(str(user.id))
                assert result is not None, \
                    f'loader вернул None при валидной сессии ' \
                    f'(token={token[:8]}, sess_valid={sess2.is_valid()}, ' \
                    f'user={u2.id}, diff={diff2})'
                assert result.id == user.id, f'Загружен другой пользователь: {result.id}'

            results.append(('[OK]', 'user_loader: проверка серверной сессии работает'))
    except Exception as exc:
        results.append(('[FAIL]', f'user_loader: {exc}'))

    print_results(results)


def print_results(results):
    print()
    print('=' * 60)
    print('  ВЕРИФИКАЦИЯ ЭТАПА B — Слой безопасности')
    print('=' * 60)
    for status, msg in results:
        print(f'  {status}  {msg}')
    print('=' * 60)

    fails = [r for r in results if r[0] == '[FAIL]']
    warns = [r for r in results if r[0] == '[WARN]']

    if fails:
        print(f'  ИТОГ: {len(fails)} ошибок, {len(warns)} предупреждений из {len(results)} проверок')
        sys.exit(1)
    elif warns:
        print(f'  ИТОГ: {len(warns)} предупреждений из {len(results)} проверок (ошибок нет)')
        sys.exit(0)
    else:
        print(f'  ИТОГ: все {len(results)} проверок пройдены успешно')
        sys.exit(0)


if __name__ == '__main__':
    main()
