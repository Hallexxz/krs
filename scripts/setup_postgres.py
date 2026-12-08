#!/usr/bin/env python
"""
Создание пользователя и базы данных PostgreSQL.

Выполняет шаг из README автоматически:
  1. CREATE USER art_app (если не существует)
  2. CREATE DATABASE art_workshop OWNER art_app (если не существует)
  3. GRANT привилегии

Подключение к серверу выполняется как суперпользователь postgres,
поэтому нужен пароль суперпользователя (тот, что вы вводили при установке).

Запуск:
    python scripts/setup_postgres.py
    python scripts/setup_postgres.py --super-password=<пароль>   # если в .env другой

Скрипт идемпотентен: повторный запуск безопасен (ничего не ломает).
"""
import sys
import os
import argparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    parser = argparse.ArgumentParser(
        description='Создание пользователя и БД для приложения',
    )
    parser.add_argument('--super-password', help='Пароль суперпользователя postgres')
    parser.add_argument('--app-password', help='Пароль пользователя art_app')
    args = parser.parse_args()

    from dotenv import load_dotenv
    load_dotenv()

    host = os.environ.get('DB_HOST', 'localhost')
    port = os.environ.get('DB_PORT', '5432')
    db_name = os.environ.get('DB_NAME', 'art_workshop')
    db_user = os.environ.get('DB_USER', 'art_app')

    # Пароль суперпользователя: явный аргумент > env > пароль из .env
    super_password = args.super_password or os.environ.get('PG_SUPER_PASSWORD') or os.environ.get('DB_PASSWORD', '')
    # Пароль art_app: явный аргумент > env > значение по умолчанию из README
    app_password = args.app_password or os.environ.get('PG_APP_PASSWORD') or 'art_app_pass'

    import psycopg2

    print('Создание пользователя и БД')
    print('=' * 60)
    print(f'  Сервер:   {host}:{port}')
    print(f'  БД:       {db_name}')
    print(f'  Пользователь: {db_user}')
    print()

    # Подключение как суперпользователь
    try:
        conn = psycopg2.connect(
            host=host, port=port, user='postgres', dbname='postgres',
            password=super_password, connect_timeout=5,
        )
        conn.autocommit = True
        print('  [OK] Подключение как postgres — успешно')
    except Exception as exc:
        print('[ERROR] Не удалось подключиться как postgres (суперпользователь).')
        print(f'  {exc}')
        print()
        print('Возможные причины:')
        print('  1. Неверный пароль суперпользователя. Укажите его так:')
        print('     python scripts/setup_postgres.py --super-password=ВАШ_ПАРОЛЬ')
        print('  2. PostgreSQL не запущен (служба postgresql-x64-17).')
        sys.exit(1)

    cur = conn.cursor()

    # Шаг 1: пользователь
    cur.execute('SELECT 1 FROM pg_roles WHERE rolname = %s', (db_user,))
    if cur.fetchone():
        print(f'  [OK] Пользователь «{db_user}» уже существует')
    else:
        cur.execute(
            f'CREATE USER {db_user} WITH PASSWORD %s',
            (app_password,),
        )
        print(f'  [OK] Пользователь «{db_user}» создан (пароль из конфигурации)')

    # Шаг 2: база данных
    cur.execute('SELECT 1 FROM pg_database WHERE datname = %s', (db_name,))
    if cur.fetchone():
        print(f'  [OK] База «{db_name}» уже существует')
    else:
        cur.execute(
            f'CREATE DATABASE {db_name} OWNER {db_user}',
        )
        print(f'  [OK] База «{db_name}» создана (владелец {db_user})')

    # Шаг 3: привилегии (на случай, если владелец не совпадает)
    cur.execute(f'GRANT ALL PRIVILEGES ON DATABASE {db_name} TO {db_user}')

    # Шаг 4: роль datalens_ro (только чтение, для Yandex DataLens)
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'datalens_ro'")
    if cur.fetchone():
        print('  [OK] Роль «datalens_ro» уже существует')
    else:
        cur.execute("CREATE ROLE datalens_ro LOGIN PASSWORD 'datalens_ro_pass'")
        print('  [OK] Роль «datalens_ro» создана (только чтение, для DataLens)')

    cur.close()
    conn.close()

    print()
    print('=' * 60)
    print('  Готово! Теперь проверьте подключение:')
    print(f'    python scripts/diag_postgres.py')
    print(f'  или запустите приложение напрямую:')
    print(f'    python scripts/run_all.py --seed --csv')
    print('=' * 60)
    print()
    print('Если в .env (DB_PASSWORD) указан другой пароль,')
    print('чем созданный у art_app — приведите их в соответствие.')


if __name__ == '__main__':
    main()