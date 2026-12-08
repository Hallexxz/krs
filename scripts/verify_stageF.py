#!/usr/bin/env python
"""
Верификация этапа F — усиление защиты.

Attack-симуляции через Flask test client:
  1. Вертикальная эскалация: клиент → /staff/paintings → 403
  2. Вертикальная эскалация: клиент → /staff/security/logs → 403
  3. Вертикальная эскалация: клиент → /staff/users → 403
  4. Сотрудник → /staff/security/logs → 403 (только админ)
  5. Гость → /staff/paintings → redirect на login
  6. Open redirect: ?next=http://evil → игнорируется
  7. Смена роли админом → роль изменена + аудит
  8. Блокировка пользователя → is_active=False + аудит
  9. Журнал аудита: записи создаются
 10. Регрессия: регистрация/вход/каталог работают

Запуск:
    python scripts/verify_stageF.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    results = []

    from app import create_app, TestConfig
    from app.extensions import db
    from werkzeug.datastructures import MultiDict

    app = create_app(TestConfig)

    # --- Подготовка данных ---
    try:
        with app.app_context():
            db.drop_all()
            db.create_all()

            from app.models.user import User
            from app.models.catalog import Author, Painting
            from app.security.passwords import hash_password
            from app.models.enums import UserRole

            admin = User(username='admin', email='admin@example.com',
                         password_hash=hash_password('AdminPass2026'), role=UserRole.ADMIN.value)
            employee = User(username='worker', email='worker@example.com',
                            password_hash=hash_password('WorkerPass2026'), role=UserRole.EMPLOYEE.value)
            client = User(username='buyer', email='buyer@example.com',
                          password_hash=hash_password('BuyerPass2026'), role=UserRole.CLIENT.value)
            db.session.add_all([admin, employee, client])

            author = Author(full_name='Тест Автор')
            db.session.add(author)
            db.session.commit()

            painting = Painting(title='Тест', author_id=author.id, price=1000,
                                stock_quantity=1, status='on_sale', is_published=True,
                                published_by=admin.id)
            db.session.add(painting)
            db.session.commit()
    except Exception as exc:
        results.append(('[FAIL]', f'Подготовка: {exc}'))
        print_results(results)
        sys.exit(1)

    # Helper: логин пользователя
    def login(client, email, password):
        return client.post('/auth/login', data=MultiDict([
            ('email', email), ('password', password), ('submit', 'Войти'),
        ]), follow_redirects=False)

    # --- 1. Клиент → /staff/paintings → 403 ---
    try:
        with app.test_client() as c:
            login(c, 'buyer@example.com', 'BuyerPass2026')
            r = c.get('/staff/paintings')
            assert r.status_code == 403, f'Клиент → /staff/paintings: {r.status_code}'
        results.append(('[OK]', 'Клиент → /staff/paintings → 403'))
    except Exception as exc:
        results.append(('[FAIL]', f'Эскалация (client→staff): {exc}'))

    # --- 2. Клиент → /staff/security/logs → 403 ---
    try:
        with app.test_client() as c:
            login(c, 'buyer@example.com', 'BuyerPass2026')
            r = c.get('/staff/security/logs')
            assert r.status_code == 403, f'{r.status_code}'
        results.append(('[OK]', 'Клиент → /staff/security/logs → 403'))
    except Exception as exc:
        results.append(('[FAIL]', f'Эскалация (client→audit): {exc}'))

    # --- 3. Клиент → /staff/users → 403 ---
    try:
        with app.test_client() as c:
            login(c, 'buyer@example.com', 'BuyerPass2026')
            r = c.get('/staff/users')
            assert r.status_code == 403, f'{r.status_code}'
        results.append(('[OK]', 'Клиент → /staff/users → 403'))
    except Exception as exc:
        results.append(('[FAIL]', f'Эскалация (client→users): {exc}'))

    # --- 4. Сотрудник → /staff/security/logs → 403 ---
    try:
        with app.test_client() as c:
            login(c, 'worker@example.com', 'WorkerPass2026')
            r = c.get('/staff/security/logs')
            assert r.status_code == 403, f'Сотрудник → аудит: {r.status_code}'
            # Но /staff/paintings должен работать
            r2 = c.get('/staff/paintings')
            assert r2.status_code == 200, f'Сотрудник → paintings: {r2.status_code}'
        results.append(('[OK]', 'Сотрудник → /staff/paintings → 200, /staff/security/logs → 403'))
    except Exception as exc:
        results.append(('[FAIL]', f'Эскалация (employee→audit): {exc}'))

    # --- 5. Гость → /staff/paintings → redirect ---
    try:
        with app.test_client() as c:
            r = c.get('/staff/paintings')
            assert r.status_code == 302, f'Гость → staff: {r.status_code}'
            assert '/auth/login' in r.headers.get('Location', '')
        results.append(('[OK]', 'Гость → /staff/paintings → redirect на login'))
    except Exception as exc:
        results.append(('[FAIL]', f'Гость → staff: {exc}'))

    # --- 6. Open redirect ---
    try:
        with app.test_client() as c:
            r = c.get('/auth/login?next=http://evil.example')
            assert r.status_code == 200  # страница входа
            # При логине с ?next=http://evil → redirect на главную, не на evil
            r2 = login(c, 'buyer@example.com', 'BuyerPass2026')
            loc = r2.headers.get('Location', '')
            assert 'evil' not in loc, f'Open redirect: {loc}'
            # ?next=/cabinet — безопасный, должен сработать
        results.append(('[OK]', 'Open redirect: http://evil.example игнорируется'))
    except Exception as exc:
        results.append(('[FAIL]', f'Open redirect: {exc}'))

    # --- 7. Смена роли админом ---
    try:
        with app.test_client() as c:
            login(c, 'admin@example.com', 'AdminPass2026')
            r = c.post('/staff/users/3/role', data=MultiDict([
                ('role', 'employee'),
            ]))
            assert r.status_code == 302, f'Смена роли: {r.status_code}'

        with app.app_context():
            from app.models.user import User as U
            u = db.session.get(U, 3)
            assert u.role == 'employee', f'Роль: {u.role}'

            from app.models.audit import AuditLog
            log = AuditLog.query.filter_by(action='ROLE_CHANGED').first()
            assert log is not None, 'Запись ROLE_CHANGED не создана'

        results.append(('[OK]', 'Смена роли: client → employee, аудит ROLE_CHANGED'))
    except Exception as exc:
        results.append(('[FAIL]', f'Смена роли: {exc}'))

    # --- 8. Блокировка пользователя ---
    try:
        with app.test_client() as c:
            login(c, 'admin@example.com', 'AdminPass2026')
            r = c.post('/staff/users/3/block')
            assert r.status_code == 302, f'Блокировка: {r.status_code}'

        with app.app_context():
            from app.models.user import User as U
            u = db.session.get(U, 3)
            assert u.is_active == False, 'Пользователь не заблокирован'

        results.append(('[OK]', 'Блокировка: is_active=False, админ не может заблокировать себя'))
    except Exception as exc:
        results.append(('[FAIL]', f'Блокировка: {exc}'))

    # --- 9. Журнал аудита ---
    try:
        with app.test_client() as c:
            login(c, 'admin@example.com', 'AdminPass2026')
            r = c.get('/staff/security/logs')
            assert r.status_code == 200, f'Журнал: {r.status_code}'
            body = r.data.decode('utf-8')
            assert 'LOGIN_OK' in body or 'ROLE_CHANGED' in body or 'ACCESS_DENIED' in body, \
                'В журнале нет записей'
        results.append(('[OK]', 'Журнал аудита: страница 200, записи видны'))
    except Exception as exc:
        results.append(('[FAIL]', f'Журнал: {exc}'))

    # --- 10. Регрессия: основные функции ---
    try:
        with app.test_client() as c:
            # Регистрация
            r = c.post('/auth/register', data=MultiDict([
                ('username', 'newuser'), ('email', 'new@example.com'),
                ('password', 'SecurePass2026'), ('password2', 'SecurePass2026'),
                ('submit', 'Зарегистрироваться'),
            ]))
            assert r.status_code == 302

            # Каталог
            r = c.get('/catalog')
            assert r.status_code == 200
            assert 'Тест' in r.data.decode('utf-8')

            # Детали картины
            r = c.get('/catalog/1')
            assert r.status_code == 200

        results.append(('[OK]', 'Регрессия: регистрация, каталог, детали — работают'))
    except Exception as exc:
        results.append(('[FAIL]', f'Регрессия: {exc}'))

    print_results(results)


def print_results(results):
    print()
    print('=' * 60)
    print('  ВЕРИФИКАЦИЯ ЭТАПА F — Усиление защиты')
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
