#!/usr/bin/env python
"""
Выгрузка витрин для Yandex DataLens в CSV.

Создаёт 4 файла в out/datalens/:
  1. v_catalog_analytics.csv   — каталог: картины, авторы, цены, статусы
  2. v_sales_summary.csv       — продажи: заказы, позиции, платежи
  3. v_classes_load.csv        — мастер-классы: вместимость и загрузка
  4. v_users_activity.csv      — активность пользователей (без ПДн)

CSV: UTF-8, разделитель — запятая, даты в ISO-8601, числа с точкой.

Запуск:
    python scripts/export_datalens_csv.py
"""
import sys
import os
import csv
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def export_csv(query_sql, output_filename, description):
    """
    Выполнить SQL и записать результат в CSV.
    """
    from app import create_app
    from app.extensions import db

    app = create_app()
    out_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'out', 'datalens',
    )
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, output_filename)

    with app.app_context():
        try:
            result = db.session.execute(db.text(query_sql))
        except Exception as exc:
            print(f'[ERROR] Не удалось выполнить запрос для {output_filename}: {exc}')
            return 0

        columns = list(result.keys())
        rows = result.fetchall()

        with open(out_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f, delimiter=',', quotechar='"', quoting=csv.QUOTE_MINIMAL)
            writer.writerow(columns)
            for row in rows:
                writer.writerow([
                    _format_value(val) for val in row
                ])

        print(f'  [OK] {output_filename}: {len(rows)} строк, {len(columns)} колонок')
        return len(rows)


def _format_value(val):
    """Преобразовать значение в строку для CSV."""
    if val is None:
        return ''
    if isinstance(val, datetime):
        return val.isoformat()
    if isinstance(val, (int, float)):
        return str(val)
    if hasattr(val, '__float__'):  # Decimal
        return str(val)
    return str(val)


def export_all():
    print('Выгрузка витрин для Yandex DataLens...')
    print()

    # 1. Каталог
    q1 = """
        SELECT
            p.id AS painting_id,
            p.title,
            a.full_name AS author_name,
            p.style,
            p.technique,
            p.price,
            p.stock_quantity,
            p.status AS painting_status,
            p.is_published,
            p.published_at,
            p.created_at,
            p.year_created,
            p.width_cm,
            p.height_cm
        FROM paintings p
        JOIN authors a ON p.author_id = a.id
        ORDER BY p.id
    """
    export_csv(q1, 'v_catalog_analytics.csv', 'Каталог картин')

    # 2. Продажи
    q2 = """
        SELECT
            o.id AS order_id,
            o.order_number,
            o.user_id,
            u.username AS buyer_username,
            o.status AS order_status,
            o.total_amount,
            o.created_at AS order_created_at,
            o.paid_at,
            o.cancelled_at,
            oi.painting_id,
            p.title AS painting_title,
            a.full_name AS author_name,
            p.style,
            oi.quantity,
            oi.unit_price,
            oi.line_total,
            pay.status AS payment_status,
            pay.card_last4,
            pay.provider AS payment_provider,
            pay.transaction_id,
            pay.created_at AS payment_created_at
        FROM orders o
        JOIN users u ON o.user_id = u.id
        JOIN order_items oi ON oi.order_id = o.id
        JOIN paintings p ON oi.painting_id = p.id
        JOIN authors a ON p.author_id = a.id
        LEFT JOIN payments pay ON pay.order_id = o.id
        ORDER BY o.id
    """
    export_csv(q2, 'v_sales_summary.csv', 'Продажи')

    # 3. Мастер-классы
    q3 = """
        SELECT
            mc.id AS master_class_id,
            mc.title,
            mc.instructor,
            mc.scheduled_at,
            mc.duration_minutes,
            mc.capacity,
            mc.price,
            mc.status AS class_status,
            mc.room,
            COUNT(e.id) FILTER (WHERE e.status = 'enrolled') AS enrolled_count,
            COUNT(e.id) FILTER (WHERE e.status = 'waitlist') AS waitlist_count,
            COUNT(e.id) FILTER (WHERE e.status = 'attended') AS attended_count,
            COUNT(e.id) FILTER (WHERE e.status = 'no_show') AS no_show_count,
            mc.capacity - COUNT(e.id) FILTER (WHERE e.status = 'enrolled') AS free_slots
        FROM master_classes mc
        LEFT JOIN enrollments e ON e.master_class_id = mc.id
        GROUP BY mc.id, mc.title, mc.instructor, mc.scheduled_at,
                 mc.duration_minutes, mc.capacity, mc.price, mc.status, mc.room
        ORDER BY mc.id
    """
    export_csv(q3, 'v_classes_load.csv', 'Мастер-классы')

    # 4. Активность пользователей (без ПДн)
    q4 = """
        SELECT
            u.id AS user_id,
            u.username,
            u.role,
            u.is_active,
            u.created_at,
            u.last_login_at,
            COUNT(DISTINCT o.id) AS orders_count,
            COALESCE(SUM(o.total_amount), 0) AS total_spent,
            COUNT(DISTINCT e.id) AS enrollments_count
        FROM users u
        LEFT JOIN orders o ON o.user_id = u.id
        LEFT JOIN enrollments e ON e.user_id = u.id
        GROUP BY u.id, u.username, u.role, u.is_active, u.created_at, u.last_login_at
        ORDER BY u.id
    """
    export_csv(q4, 'v_users_activity.csv', 'Активность пользователей')

    print()
    print('Готово! Файлы в out/datalens/')
    print('Загрузите их в Yandex DataLens как датасеты (CSV-подключение).')


if __name__ == '__main__':
    export_all()
