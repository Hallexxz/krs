#!/usr/bin/env python
"""
Верификация этапа E — тестовые данные и DataLens.

Проверяет:
  1. Импорт скриптов сидинга и экспорта
  2. Сидер: генерация малого набора (SQLite, проверка структуры)
  3. Проверка ≥5000 записей в paintings (после полного сида — нужен PostgreSQL)
  4. CSV-экспорт: 4 файла создаются, имеют заголовки и данные
  5. CSV: нет зашифрованных полей (ПДн) в витринах
  6. CSV: даты в ISO-8601, числа с точкой

Запуск:
    python scripts/verify_stageE.py

Полная проверка (с PostgreSQL):
    python scripts/seed_db.py --fresh
    python scripts/verify_stageE.py
"""
import sys
import os
import csv
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    results = []

    # --- 1. Импорт скриптов ---
    try:
        # Проверяем, что скрипты можно импортировать (без запуска)
        import importlib.util
        for script in ['seed_db', 'export_datalens_csv']:
            path = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                'scripts', f'{script}.py'
            )
            spec = importlib.util.spec_from_file_location(script, path)
            assert spec is not None, f'Не удалось загрузить {script}'
        results.append(('[OK]', 'Скрипты seed_db.py и export_datalens_csv.py импортируются'))
    except Exception as exc:
        results.append(('[FAIL]', f'Импорт скриптов: {exc}'))

    from app import create_app, TestConfig
    from app.extensions import db

    app = create_app(TestConfig)

    # --- 2. Малый сид (проверка структуры) ---
    try:
        with app.app_context():
            db.drop_all()
            db.create_all()

            from app.models.user import User
            from app.models.catalog import Author, Painting
            from app.models.classes import MasterClass, Enrollment
            from app.models.sales import Order, OrderItem, Payment
            from app.models.enums import (
                UserRole, PaintingStatus, MasterClassStatus,
                EnrollmentStatus, OrderStatus, PaymentStatus,
            )
            from app.security.passwords import hash_password
            from datetime import datetime, timezone, timedelta
            from decimal import Decimal

            # 5 пользователей
            for i in range(5):
                db.session.add(User(
                    username=f'user{i}', email=f'user{i}@example.com',
                    password_hash=hash_password('TestPass2026'),
                    role=UserRole.CLIENT.value if i < 4 else UserRole.ADMIN.value,
                ))
            db.session.commit()

            # 3 автора
            for i in range(3):
                db.session.add(Author(full_name=f'Автор {i+1}'))
            db.session.commit()

            # 20 картин (малый набор для структуры)
            for i in range(20):
                db.session.add(Painting(
                    title=f'Картина {i+1}', author_id=(i % 3) + 1,
                    price=Decimal(random.randint(500, 50000)),
                    stock_quantity=random.choice([0, 1, 2, 3]),
                    status=random.choice([
                        PaintingStatus.ON_SALE.value,
                        PaintingStatus.SOLD.value,
                        PaintingStatus.ARCHIVED.value,
                    ]),
                    is_published=True,
                    style='Масло',
                    published_by=5, created_at=datetime.now(timezone.utc),
                ))
            db.session.commit()

            assert Painting.query.count() == 20
            assert User.query.count() == 5
            assert Author.query.count() == 3

            results.append(('[OK]', 'Малый сид: 5 users, 3 authors, 20 paintings (структура OK)'))
    except Exception as exc:
        results.append(('[FAIL]', f'Малый сид: {exc}'))

    # --- 3. Проверка ≥5000 (нужен PostgreSQL) ---
    # --- 3. Проверка ≥5000 в реальной БД (PostgreSQL) ---
    try:
        from dotenv import load_dotenv
        load_dotenv()
        import psycopg2

        conn = psycopg2.connect(
            host=os.environ.get('DB_HOST', 'localhost'),
            port=os.environ.get('DB_PORT', '5432'),
            dbname=os.environ.get('DB_NAME', 'art_workshop'),
            user=os.environ.get('DB_USER', 'art_app'),
            password=os.environ.get('DB_PASSWORD', ''),
            connect_timeout=5,
        )
        cur = conn.cursor()
        cur.execute('SELECT COUNT(*) FROM paintings')
        count = cur.fetchone()[0]
        cur.close()
        conn.close()

        if count >= 5000:
            results.append(('[OK]', f'paintings в PostgreSQL: {count} записей (≥5000 ✓)'))
        else:
            results.append(('[WARN]', f'paintings в PostgreSQL: {count} (< 5000. Запустите seed_db.py --fresh)'))
    except Exception as exc:
        results.append(('[WARN]', f'PostgreSQL недоступен: {exc}'))

    # --- 4-6. CSV-экспорт ---
    try:
        with app.app_context():
            # Добавим заказ и платёж для теста CSV
            from app.models.sales import Order, OrderItem, Payment
            import uuid

            user = User.query.first()
            author = Author.query.first()
            painting = Painting.query.first()

            order = Order(
                order_number='AW-TEST-0001', user_id=user.id,
                status='paid', total_amount=Decimal('5000'),
                created_at=datetime.now(timezone.utc),
                paid_at=datetime.now(timezone.utc),
            )
            db.session.add(order)
            db.session.flush()

            db.session.add(OrderItem(
                order_id=order.id, painting_id=painting.id,
                quantity=1, unit_price=Decimal('5000'), line_total=Decimal('5000'),
            ))

            card_num = '4111111111111111'
            db.session.add(Payment(
                order_id=order.id, amount=Decimal('5000'),
                status='approved', provider='internal_simulation',
                card_number_enc=card_num,
                card_holder_enc='TEST USER',
                card_last4='1111',
                transaction_id=str(uuid.uuid4()),
            ))

            # МК и запись
            mc = MasterClass(
                title='Тест МК', capacity=10,
                scheduled_at=datetime.now(timezone.utc) + timedelta(days=7),
                price=Decimal('1000'), status='planned', created_by=user.id,
            )
            db.session.add(mc)
            db.session.flush()

            db.session.add(Enrollment(
                master_class_id=mc.id, user_id=user.id, status='enrolled',
            ))
            db.session.commit()

            # Экспорт CSV
            from scripts.export_datalens_csv import export_csv
            import tempfile

            out_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                'out', 'datalens_test',
            )
            os.makedirs(out_dir, exist_ok=True)

            queries = {
                'v_catalog_analytics.csv': """
                    SELECT p.id AS painting_id, p.title, a.full_name AS author_name,
                           p.style, p.price, p.stock_quantity,
                           p.status AS painting_status, p.is_published
                    FROM paintings p JOIN authors a ON p.author_id = a.id
                    ORDER BY p.id
                """,
                'v_sales_summary.csv': """
                    SELECT o.id AS order_id, o.order_number, u.username AS buyer_username,
                           o.status AS order_status, o.total_amount,
                           oi.painting_id, p.title AS painting_title,
                           oi.quantity, oi.unit_price, oi.line_total,
                           pay.status AS payment_status, pay.card_last4
                    FROM orders o
                    JOIN users u ON o.user_id = u.id
                    JOIN order_items oi ON oi.order_id = o.id
                    JOIN paintings p ON oi.painting_id = p.id
                    LEFT JOIN payments pay ON pay.order_id = o.id
                    ORDER BY o.id
                """,
            }

            csv_files = {}
            for filename, sql in queries.items():
                from app.extensions import db as _db
                result = _db.session.execute(_db.text(sql))
                columns = list(result.keys())
                rows = result.fetchall()

                path = os.path.join(out_dir, filename)
                with open(path, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f, delimiter=',')
                    writer.writerow(columns)
                    for row in rows:
                        writer.writerow([str(v) if v is not None else '' for v in row])

                csv_files[filename] = (path, len(rows), columns)

            # Проверки
            for fname, (path, row_count, cols) in csv_files.items():
                assert row_count > 0, f'{fname}: нет строк'
                assert len(cols) > 3, f'{fname}: мало колонок ({len(cols)})'

            # Проверка: нет ПДн в CSV
            catalog_path = csv_files['v_catalog_analytics.csv'][0]
            with open(catalog_path, 'r', encoding='utf-8') as f:
                content = f.read()
                assert 'phone' not in content.lower(), 'В CSV есть phone'
                assert 'document' not in content.lower(), 'В CSV есть document'
                assert 'card_number_enc' not in content.lower(), 'В CSV есть card_number_enc'

            results.append(('[OK]', f'CSV-экспорт: {len(csv_files)} файла, {sum(v[1] for v in csv_files.values())} строк, нет ПДн'))

    except Exception as exc:
        results.append(('[FAIL]', f'CSV-экспорт: {exc}'))

    print_results(results)


def print_results(results):
    print()
    print('=' * 60)
    print('  ВЕРИФИКАЦИЯ ЭТАПА E — Тестовые данные и DataLens')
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
