#!/usr/bin/env python
"""
Инициализация базы данных.

Создаёт все таблицы из SQLAlchemy-моделей (db.create_all)
и выполняет datalens_roles.sql (витрины + read-only роль).

Запуск:
    python scripts/init_db.py

Требует установленный PostgreSQL и заполненный .env.
"""
import sys
import os

# Добавить корень проекта в sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.extensions import db


def init_database():
    app = create_app()
    with app.app_context():
        # 1. Создание таблиц из моделей
        db.create_all()
        print('[OK] Таблицы созданы (или уже существуют)')

        # 2. Выполнение datalens_roles.sql (витрины + роль datalens_ro)
        sql_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'sql', 'datalens_roles.sql',
        )
        if os.path.exists(sql_path):
            with open(sql_path, 'r', encoding='utf-8') as f:
                sql = f.read()

            # psycopg2 может выполнять несколько операторов в одном вызове
            conn = db.engine.raw_connection()
            try:
                cursor = conn.cursor()
                cursor.execute(sql)
                conn.commit()
                cursor.close()
                print('[OK] Витрины и роль datalens_ro созданы')
            except Exception as exc:
                conn.rollback()
                print(f'[WARN] datalens_roles.sql: {exc}')
            finally:
                conn.close()
        else:
            print('[WARN] Файл sql/datalens_roles.sql не найден')

        # 3. Проверка: вывод списка таблиц
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        tables = inspector.get_table_names()
        print(f'\n  Таблиц в БД: {len(tables)}')
        for t in sorted(tables):
            print(f'    - {t}')


if __name__ == '__main__':
    init_database()
