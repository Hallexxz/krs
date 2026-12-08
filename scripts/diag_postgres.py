#!/usr/bin/env python
"""Диагностика подключения к PostgreSQL."""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def try_connect(label, host, port, user, password, dbname):
    import psycopg2
    try:
        conn = psycopg2.connect(
            host=host, port=port, user=user, password=password, dbname=dbname,
            connect_timeout=5,
        )
        cur = conn.cursor()
        cur.execute('SELECT version()')
        ver = cur.fetchone()[0]
        cur.close()
        conn.close()
        print(f'  [OK]   {label}: подключение успешно')
        print(f'        {ver.split(",")[0]}')
        return True
    except psycopg2.OperationalError as exc:
        print(f'  [FAIL] {label}:')
        for line in str(exc).split('\n'):
            if line.strip():
                print(f'        {line.strip()}')
        return False
    except Exception as exc:
        print(f'  [FAIL] {label}: {exc}')
        return False


def list_roles_and_dbs(host, port, user, password):
    """Если удастся подключиться как суперпользователь — покажем роли и БД."""
    import psycopg2
    try:
        conn = psycopg2.connect(
            host=host, port=port, user=user, password=password, dbname='postgres',
            connect_timeout=5,
        )
        cur = conn.cursor()

        cur.execute("SELECT rolname FROM pg_roles WHERE rolname NOT LIKE 'pg_%' ORDER BY rolname")
        roles = [r[0] for r in cur.fetchall()]
        print(f'\n  Роли в кластере: {", ".join(roles)}')

        cur.execute("SELECT datname FROM pg_database ORDER BY datname")
        dbs = [d[0] for d in cur.fetchall()]
        print(f'  Базы данных: {", ".join(dbs)}')

        cur.close()
        conn.close()
        return True
    except Exception as exc:
        print(f'  [FAIL] Не удалось подключиться как суперпользователь: {exc}')
        return False


def main():
    from dotenv import load_dotenv
    load_dotenv()

    host = os.environ.get('DB_HOST', 'localhost')
    port = os.environ.get('DB_PORT', '5432')
    dbname = os.environ.get('DB_NAME', 'art_workshop')
    user = os.environ.get('DB_USER', 'art_app')
    password = os.environ.get('DB_PASSWORD', '')
    env_hint = os.environ.get('POSTGRES_PASSWORD', '')

    print('Диагностика подключения к PostgreSQL')
    print('=' * 60)
    print(f'  Параметры из .env:')
    print(f'    DB_HOST={host}  DB_PORT={port}')
    print(f'    DB_NAME={dbname}  DB_USER={user}')
    print(f'    DB_PASSWORD=*** (длина {len(password)})')
    print()

    print('Попытки подключения:')
    print('-' * 60)

    # 1. Точная конфигурация из .env
    ok1 = try_connect('1. .env: art_app@art_workshop',
                      host, port, user, password, dbname)

    # 2. Пробуем postgres-пользователя с тем же паролем (если art_app не создан)
    ok2 = try_connect('2. postgres@postgres (суперпользователь, пароль из .env)',
                      host, port, 'postgres', password, 'postgres')

    # 3. Если после .env есть POSTGRES_PASSWORD — пробуем и его
    if env_hint:
        ok3 = try_connect('3. postgres@postgres (пароль из POSTGRES_PASSWORD)',
                          host, port, 'postgres', env_hint, 'postgres')
    else:
        ok3 = False

    print()
    print('=' * 60)

    if ok2 or ok3:
        # Сумели подключиться как суперпользователь — список ролей и БД
        print('Список ролей и баз (через postgres):')
        list_roles_and_dbs(host, port, 'postgres', password if ok2 else env_hint)
    elif ok1:
        print('Подключение с параметрами .env РАБОТАЕТ. Проблема в другом.')
    else:
        print('Выводы:')
        print('  1. Сервер PostgreSQL запущен, но параметры из .env не работают.')
        print('  2. Наиболее вероятные причины:')
        print('     - DB_PASSWORD в .env не совпадает с паролем пользователя art_app')
        print('       (вы указали пароль суперпользователя postgres, а не art_app)')
        print('     - Пользователь art_app не создан (создан только postgres)')
        print('     - База art_workshop не создана')

    # Проверка PATH для psql/pg_dump
    print()
    print('Проверка PATH для psql/pg_dump:')
    bin_dir = r'C:\Program Files\PostgreSQL\17\bin'
    if os.path.exists(bin_dir):
        for tool in ['psql.exe', 'pg_dump.exe']:
            path = os.path.join(bin_dir, tool)
            print(f'  {"[OK]  " if os.path.exists(path) else "[нет]"} {tool}: {path}')
        in_path = bin_dir.lower() in os.environ.get('PATH', '').lower()
        print(f'  Каталог bin в PATH: {"да" if in_path else "НЕТ — нужно добавить!"}')
    else:
        print(f'  Каталог {bin_dir} НЕ найден. Проверьте версию PostgreSQL (16? 17?).')


if __name__ == '__main__':
    main()