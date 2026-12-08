#!/usr/bin/env python
"""
Резервное копирование БД для переноса на другой компьютер.

Использует pg_dump (входит в установку PostgreSQL).
Создаёт backup/db_dump.sql — полный дамп БД (схема + данные).

Запуск:
    python scripts/backup_db.py

Файл backup/db_dump.sql вместе с папкой проекта копируется на флешку.
"""
import sys
import os
import subprocess
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def find_binary(name):
    """
    Найти бинарник PostgreSQL (pg_dump, psql).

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


def backup():
    from app import create_app

    app = create_app()

    # Параметры подключения из конфигурации
    db_host = app.config['DB_HOST']
    db_port = app.config['DB_PORT']
    db_name = app.config['DB_NAME']
    db_user = app.config['DB_USER']
    db_password = app.config['DB_PASSWORD']

    pg_dump = find_binary('pg_dump')
    if pg_dump is None:
        print('[ERROR] pg_dump не найден. Установите PostgreSQL')
        print('  или добавьте каталог bin в PATH.')
        sys.exit(1)

    # Папка для бэкапа
    backup_dir = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'backup',
    )
    os.makedirs(backup_dir, exist_ok=True)

    dump_file = os.path.join(backup_dir, 'db_dump.sql')

    # Переменная окружения PGPASSWORD для pg_dump
    env = os.environ.copy()
    env['PGPASSWORD'] = db_password

    print(f'Создание дампа БД «{db_name}»...')
    print(f'  Сервер: {db_host}:{db_port}')
    print(f'  Пользователь: {db_user}')
    print(f'  Файл: {dump_file}')
    print(f'  pg_dump: {pg_dump}')

    cmd = [
        pg_dump,
        '-h', db_host,
        '-p', str(db_port),
        '-U', db_user,
        '-d', db_name,
        '--format=plain',
        '--no-owner',
        '--no-privileges',
        '--encoding=UTF8',
        '-f', dump_file,
    ]

    try:
        result = subprocess.run(
            cmd, env=env,
            capture_output=True, text=True,
            timeout=120,
        )
        if result.returncode != 0:
            print(f'[ERROR] pg_dump вернул код {result.returncode}')
            print(f'  stderr: {result.stderr}')
            sys.exit(1)
    except subprocess.TimeoutExpired:
        print('[ERROR] pg_dump превысил время ожидания (120 сек)')
        sys.exit(1)

    # Проверка размера
    size = os.path.getsize(dump_file)
    size_mb = size / (1024 * 1024)

    # Дополнительно: копия .env
    env_src = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        '.env',
    )
    if os.path.exists(env_src):
        import shutil
        env_dst = os.path.join(backup_dir, '.env.backup')
        shutil.copy2(env_src, env_dst)
        print(f'  .env скопирован в {env_dst}')

    print()
    print(f'[OK] Дамп создан: {dump_file}')
    print(f'  Размер: {size_mb:.1f} МБ')
    print(f'  Дата: {datetime.now(timezone.utc).isoformat()}')
    print()
    print('Для переноса на другой компьютер:')
    print(f'  1. Скопируйте всю папку проекта на флешку')
    print(f'  2. На другом компьютере: python scripts/restore_db.py')


if __name__ == '__main__':
    backup()
