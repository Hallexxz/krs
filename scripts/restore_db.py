#!/usr/bin/env python
"""
Восстановление БД из дампа на другом компьютере.

Создаёт БД (если не существует) и загружает данные из backup/db_dump.sql.
Использует psql (входит в установку PostgreSQL).

Запуск:
    python scripts/restore_db.py

Требует установленный PostgreSQL и .env с правильными параметрами.
"""
import sys
import os
import subprocess

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def find_binary(name):
    """
    Найти бинарник PostgreSQL (psql, pg_dump).

    1. Сначала ищем в PATH (shutil.which)
    2. Затем в стандартных каталогах установки Windows:
       C:\\Program Files\\PostgreSQL\\<версия>\\bin
    """
    import shutil
    found = shutil.which(name)
    if found:
        return found

    pg_root = os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'),
                           'PostgreSQL')
    if os.path.isdir(pg_root):
        for ver in ['18', '17', '16', '15']:
            path = os.path.join(pg_root, ver, 'bin', f'{name}.exe')
            if os.path.exists(path):
                return path
    return None


def restore():
    from app import create_app

    app = create_app()

    db_host = app.config['DB_HOST']
    db_port = app.config['DB_PORT']
    db_name = app.config['DB_NAME']
    db_user = app.config['DB_USER']
    db_password = app.config['DB_PASSWORD']

    psql = find_binary('psql')
    if psql is None:
        print('[ERROR] psql не найден. Установите PostgreSQL')
        print('  или добавьте каталог bin в PATH.')
        sys.exit(1)

    dump_file = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'backup', 'db_dump.sql',
    )

    if not os.path.exists(dump_file):
        print(f'[ERROR] Файл дампа не найден: {dump_file}')
        print('Сначала создайте дамп: python scripts/backup_db.py')
        sys.exit(1)

    env = os.environ.copy()
    env['PGPASSWORD'] = db_password

    # Шаг 1: создание БД (если не существует)
    print(f'Проверка БД «{db_name}»...')

    # Подключаемся к postgres (служебной БД) для проверки
    check_cmd = [
        psql, '-h', db_host, '-p', str(db_port),
        '-U', db_user, '-d', 'postgres', '-tAc',
        f"SELECT 1 FROM pg_database WHERE datname='{db_name}'",
    ]

    try:
        result = subprocess.run(
            check_cmd, env=env,
            capture_output=True, text=True, timeout=30,
        )
        db_exists = result.stdout.strip() == '1'
    except FileNotFoundError:
        print('[ERROR] psql не найден. Убедитесь, что PostgreSQL установлен.')
        print('  Обычно: C:\\Program Files\\PostgreSQL\\17\\bin')
        print('  Добавьте в PATH или укажите полный путь.')
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print('[ERROR] psql превысил время ожидания')
        sys.exit(1)

    if db_exists:
        print(f'  БД «{db_name}» уже существует.')
        # Удаляем существующие таблицы (чтобы избежать конфликтов)
        print('  Очистка существующих таблиц...')
        drop_cmd = [
            psql, '-h', db_host, '-p', str(db_port),
            '-U', db_user, '-d', db_name,
            '-c', 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;',
        ]
        subprocess.run(drop_cmd, env=env, capture_output=True, timeout=30)
    else:
        print(f'  БД «{db_name}» не существует. Создание...')
        create_cmd = [
            psql, '-h', db_host, '-p', str(db_port),
            '-U', db_user, '-d', 'postgres',
            '-c', f'CREATE DATABASE {db_name}',
        ]
        result = subprocess.run(
            create_cmd, env=env,
            capture_output=True, text=True, timeout=30,
        )
        if result.returncode != 0:
            print(f'[ERROR] Не удалось создать БД: {result.stderr}')
            sys.exit(1)
        print(f'  [OK] БД «{db_name}» создана')

    # Шаг 2: загрузка дампа
    print(f'Загрузка дампа из {dump_file}...')

    restore_cmd = [
        psql, '-h', db_host, '-p', str(db_port),
        '-U', db_user, '-d', db_name,
        '-f', dump_file,
    ]

    try:
        result = subprocess.run(
            restore_cmd, env=env,
            capture_output=True, text=True, timeout=300,
        )
        if result.returncode != 0:
            # psql может возвращать ненулевой код при предупреждениях
            # Проверяем, есть ли реальные ошибки
            if 'ERROR' in result.stderr:
                print(f'[WARN] psql сообщил об ошибках:')
                # Показываем только первые 5 строк ошибок
                for line in result.stderr.split('\n')[:5]:
                    if 'ERROR' in line:
                        print(f'  {line}')
            else:
                print(f'[WARN] psql вернул код {result.returncode}')
    except subprocess.TimeoutExpired:
        print('[ERROR] Загрузка превысила время (300 сек)')
        sys.exit(1)

    # Восстановление .env из бэкапа (если есть)
    env_backup = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'backup', '.env.backup',
    )
    if os.path.exists(env_backup):
        env_target = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            '.env',
        )
        if not os.path.exists(env_target):
            import shutil
            shutil.copy2(env_backup, env_target)
            print(f'  .env восстановлен из backup/.env.backup')

    # Шаг 3: витрины и роль datalens_ro
    print('Создание витрин и роли datalens_ro...')
    sql_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'sql', 'datalens_roles.sql',
    )
    if os.path.exists(sql_path):
        roles_cmd = [
            psql, '-h', db_host, '-p', str(db_port),
            '-U', db_user, '-d', db_name,
            '-f', sql_path,
        ]
        subprocess.run(roles_cmd, env=env, capture_output=True, timeout=30)

    print()
    print('[OK] Восстановление завершено!')
    print(f'  БД: {db_name}')
    print(f'  Файл дампа: {dump_file}')
    print()
    print('Теперь можно запустить приложение:')
    print('  python run.py')


if __name__ == '__main__':
    restore()
