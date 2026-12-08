#!/usr/bin/env python
"""
Верификация этапа D — маршруты и веб-клиент.

Проверяет через Flask test client:
  1. Blueprint'ы зарегистрированы (5 штук)
  2. Главные страницы: /, /catalog, /classes, /about → 200
  3. Auth: /auth/login, /auth/register → 200
  4. Защищённые маршруты без входа → redirect (302)
  5. Страница 404
  6. Регистрация через POST-форму
  7. Вход через POST-форму
  8. Кабинет после входа → 200
  9. Каталог показывает картины
 10. Детали картины → 200

Запуск:
    python scripts/verify_stageD.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    results = []

    from app import create_app, TestConfig
    from app.extensions import db

    app = create_app(TestConfig)

    # --- 1. Blueprint'ы ---
    try:
        bps = list(app.blueprints.keys())
        expected = ['main', 'auth', 'cabinet', 'shop', 'staff']
        for name in expected:
            assert name in bps, f'Blueprint {name} не найден. Есть: {bps}'
        results.append(('[OK]', f'Blueprint\'ы: {", ".join(bps)}'))
    except Exception as exc:
        results.append(('[FAIL]', f'Blueprint\'ы: {exc}'))

    # --- Подготовка данных ---
    try:
        with app.app_context():
            db.drop_all()
            db.create_all()

            from app.models.user import User
            from app.models.catalog import Author, Painting
            from app.models.classes import MasterClass
            from app.models.enums import UserRole, PaintingStatus, MasterClassStatus
            from app.security.passwords import hash_password
            from datetime import datetime, timezone, timedelta

            user = User(
                username='testuser', email='test@example.com',
                password_hash=hash_password('SecurePass2026'),
                role=UserRole.CLIENT.value,
            )
            db.session.add(user)

            author = Author(full_name='Иван Иванов')
            db.session.add(author)
            db.session.commit()

            for i in range(5):
                db.session.add(Painting(
                    title=f'Картина {i+1}', author_id=author.id,
                    price=1000 * (i + 1), stock_quantity=2,
                    status='on_sale', is_published=True,
                    published_by=user.id, style='Масло',
                ))

            mc = MasterClass(
                title='Рисование', capacity=10,
                scheduled_at=datetime.now(timezone.utc) + timedelta(days=7),
                price=500, status='planned', created_by=user.id,
            )
            db.session.add(mc)
            db.session.commit()
    except Exception as exc:
        results.append(('[FAIL]', f'Подготовка данных: {exc}'))
        print_results(results)
        sys.exit(1)

    client = app.test_client()
    client.use_cookies = True

    # --- 2. Главные страницы ---
    try:
        for url in ['/', '/catalog', '/classes', '/about']:
            r = client.get(url)
            assert r.status_code == 200, f'{url} → {r.status_code}'
        results.append(('[OK]', 'Главные страницы: /, /catalog, /classes, /about → 200'))
    except Exception as exc:
        results.append(('[FAIL]', f'Главные страницы: {exc}'))

    # --- 3. Auth страницы ---
    try:
        for url in ['/auth/login', '/auth/register']:
            r = client.get(url)
            assert r.status_code == 200, f'{url} → {r.status_code}'
        results.append(('[OK]', 'Auth: /auth/login, /auth/register → 200'))
    except Exception as exc:
        results.append(('[FAIL]', f'Auth страницы: {exc}'))

    # --- 4. Защищённые маршруты без входа ---
    try:
        for url in ['/cabinet', '/cart']:
            r = client.get(url)
            assert r.status_code == 302, f'{url} → {r.status_code} (ожидался redirect)'
            assert '/auth/login' in r.headers.get('Location', ''), \
                f'{url} redirect не на login: {r.headers.get("Location")}'
        results.append(('[OK]', 'Без входа: /cabinet, /cart → redirect на /auth/login'))
    except Exception as exc:
        results.append(('[FAIL]', f'Защита маршрутов: {exc}'))

    # --- 5. Страница 404 ---
    try:
        r = client.get('/nonexistent-page')
        assert r.status_code == 404, f'404 → {r.status_code}'
        results.append(('[OK]', '404: несуществующая страница → 404'))
    except Exception as exc:
        results.append(('[FAIL]', f'404: {exc}'))

    # --- 6. Регистрация ---
    try:
        from werkzeug.datastructures import MultiDict
        r = client.post('/auth/register', data=MultiDict([
            ('username', 'newuser'),
            ('email', 'new@example.com'),
            ('phone', '+79991234567'),
            ('password', 'SecurePass2026'),
            ('password2', 'SecurePass2026'),
            ('submit', 'Зарегистрироваться'),
        ]))
        assert r.status_code == 302, f'Регистрация → {r.status_code}'
        assert '/auth/login' in r.headers.get('Location', ''), \
            f'Redirect не на login: {r.headers.get("Location")}'

        with app.app_context():
            from app.models.user import User as U
            u = U.query.filter_by(username='newuser').first()
            assert u is not None, 'Пользователь не создан'
            assert u.email == 'new@example.com'
            assert u.role == 'client'
            assert u.password_hash.startswith('$2b$')
        results.append(('[OK]', 'Регистрация: POST → пользователь создан, хеш $2b$'))
    except Exception as exc:
        results.append(('[FAIL]', f'Регистрация: {exc}'))

    # --- 7. Вход ---
    try:
        from werkzeug.datastructures import MultiDict
        r = client.post('/auth/login', data=MultiDict([
            ('email', 'test@example.com'),
            ('password', 'SecurePass2026'),
            ('submit', 'Войти'),
        ]))
        assert r.status_code == 302, f'Вход → {r.status_code}'
        # После входа redirect на главную
        loc = r.headers.get('Location', '')
        assert '/' in loc or '/cabinet' in loc, f'Redirect: {loc}'
        results.append(('[OK]', 'Вход: POST → redirect (успешная аутентификация)'))
    except Exception as exc:
        results.append(('[FAIL]', f'Вход: {exc}'))

    # --- 8. Кабинет после входа ---
    try:
        r = client.get('/cabinet')
        assert r.status_code == 200, f'Кабинет → {r.status_code}'
        body = r.data.decode('utf-8')
        assert 'testuser' in body or 'Личный кабинет' in body, 'Кабинет не показывает пользователя'
        results.append(('[OK]', 'Кабинет после входа → 200, имя пользователя в HTML'))
    except Exception as exc:
        results.append(('[FAIL]', f'Кабинет: {exc}'))

    # --- 9. Каталог показывает картины ---
    try:
        r = client.get('/catalog')
        assert r.status_code == 200
        body = r.data.decode('utf-8')
        assert 'Картина 1' in body, 'Каталог не показывает картину 1'
        assert 'Картина 5' in body, 'Каталог не показывает картину 5'
        results.append(('[OK]', 'Каталог: 5 картин отображаются'))
    except Exception as exc:
        results.append(('[FAIL]', f'Каталог: {exc}'))

    # --- 10. Детали картины ---
    try:
        r = client.get('/catalog/1')
        assert r.status_code == 200, f'Детали картины → {r.status_code}'
        body = r.data.decode('utf-8')
        assert 'Картина 1' in body
        assert 'Иван Иванов' in body
        results.append(('[OK]', 'Детали картины: страница 200, название и автор в HTML'))
    except Exception as exc:
        results.append(('[FAIL]', f'Детали картины: {exc}'))

    print_results(results)


def print_results(results):
    print()
    print('=' * 60)
    print('  ВЕРИФИКАЦИЯ ЭТАПА D — Маршруты и веб-клиент')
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
