#!/usr/bin/env python
"""
Единый скрипт запуска всех систем.

Выполняет по порядку:
  1. Проверка версии Python
  2. Создание виртуального окружения (если нет)
  3. Установка зависимостей
  4. Проверка .env (создание из .env.example если нет)
  5. Проверка подключения к PostgreSQL
  6. Создание таблиц (init_db)
  7. (опционально) Заполнение тестовыми данными (seed_db --fresh)
  8. (опционально) Экспорт CSV для DataLens
  9. Запуск приложения

Запуск:
    python scripts/run_all.py              — без сида (только таблицы)
    python scripts/run_all.py --seed       — с сидингом (5200+ записей)
    python scripts/run_all.py --seed --csv — сидинг + CSV-экспорт
    python scripts/run_all.py --https      — запуск с HTTPS (Secure cookie)
"""
import sys
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV_PYTHON = os.path.join(ROOT, '.venv', 'Scripts', 'python.exe')
PYTHON313 = r'C:\Users\user\AppData\Local\Programs\Python\Python313\python.exe'


def step(name, func):
    print(f'\n{"="*50}')
    print(f'  {name}')
    print(f'{"="*50}')
    return func()


def check_python():
    ver = sys.version_info
    print(f'  Python {ver.major}.{ver.minor}.{ver.micro}')
    if ver.major < 3 or (ver.major == 3 and ver.minor < 11):
        print('  [ERROR] Требуется Python 3.11+')
        return False
    print('  [OK]')
    return True


def ensure_venv():
    if not os.path.exists(VENV_PYTHON):
        print('  Создание виртуального окружения...')
        py = PYTHON313 if os.path.exists(PYTHON313) else sys.executable
        subprocess.run([py, '-m', 'venv', os.path.join(ROOT, '.venv')], check=True)
        print('  [OK] venv создан')
    else:
        print('  [OK] venv уже существует')
    return True


def install_deps():
    req = os.path.join(ROOT, 'requirements.txt')
    print(f'  Установка из {req}...')
    result = subprocess.run(
        [VENV_PYTHON, '-m', 'pip', 'install', '-r', req],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        print(f'  [ERROR] pip install: {result.stderr[-500:]}')
        return False
    print('  [OK] Зависимости установлены')
    return True


def ensure_env():
    env_path = os.path.join(ROOT, '.env')
    if not os.path.exists(env_path):
        example = os.path.join(ROOT, '.env.example')
        if os.path.exists(example):
            import shutil
            shutil.copy2(example, env_path)
            print('  [WARN] .env создан из .env.example')
            print('  [WARN] Заполните SECRET_KEY и DATA_ENC_KEY в .env!')
            print('  [WARN] Команды для генерации:')
            print('    SECRET_KEY: python -c "import secrets; print(secrets.token_hex(32))"')
            print('    DATA_ENC_KEY: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"')
            return False
        else:
            print('  [ERROR] .env.example не найден')
            return False
    print('  [OK] .env существует')
    return True


def check_postgres():
    try:
        result = subprocess.run(
            [VENV_PYTHON, '-c', '''
import sys; sys.path.insert(0, ".")
from app import create_app
from app.extensions import db
app = create_app()
with app.app_context():
    from sqlalchemy import text
    db.session.execute(text("SELECT 1"))
    print("OK")
'''],
            capture_output=True, text=True, cwd=ROOT,
        )
        if 'OK' in result.stdout:
            print('  [OK] PostgreSQL подключён')
            return True
        else:
            print(f'  [ERROR] Не удалось подключиться к PostgreSQL')
            if result.stderr:
                print(f'  {result.stderr[-300:]}')
            return False
    except Exception as exc:
        print(f'  [ERROR] {exc}')
        return False


def init_db():
    print('  Создание таблиц...')
    result = subprocess.run(
        [VENV_PYTHON, os.path.join(ROOT, 'scripts', 'init_db.py')],
        capture_output=True, text=True, cwd=ROOT,
    )
    if result.returncode != 0:
        print(f'  [ERROR] {result.stderr[-300:]}')
        return False
    print(f'  {result.stdout.strip()[-200:]}')
    return True


def seed_db():
    print('  Заполнение тестовыми данными (5200+)...')
    result = subprocess.run(
        [VENV_PYTHON, os.path.join(ROOT, 'scripts', 'seed_db.py'), '--fresh'],
        capture_output=True, text=True, cwd=ROOT, timeout=300,
    )
    if result.returncode != 0:
        print(f'  [ERROR] {result.stderr[-300:]}')
        return False
    # Показываем последние строки (итоги)
    lines = result.stdout.strip().split('\n')
    for line in lines[-15:]:
        print(f'  {line}')
    return True


def export_csv():
    print('  Экспорт CSV для DataLens...')
    result = subprocess.run(
        [VENV_PYTHON, os.path.join(ROOT, 'scripts', 'export_datalens_csv.py')],
        capture_output=True, text=True, cwd=ROOT, timeout=120,
    )
    if result.returncode != 0:
        print(f'  [WARN] {result.stderr[-300:]}')
        return True  # не блокируем запуск
    print(f'  {result.stdout.strip()[-200:]}')
    return True


def run_app(https=False):
    print('\n' + '=' * 50)
    print('  Запуск приложения')
    print('=' * 50)
    cmd = [VENV_PYTHON, os.path.join(ROOT, 'run.py')]
    if https:
        cmd.append('--https')
    print(f'  Команда: {" ".join(cmd)}')
    print()
    os.chdir(ROOT)
    os.execv(VENV_PYTHON, cmd)


def main():
    do_seed = '--seed' in sys.argv
    do_csv = '--csv' in sys.argv
    do_https = '--https' in sys.argv

    print('=' * 50)
    print('  Художественная мастерская — запуск всех систем')
    print('=' * 50)

    if not step('1. Проверка Python', check_python):
        sys.exit(1)

    # Если запущен не из venv — перезапуск из venv
    if sys.executable != VENV_PYTHON and os.path.exists(VENV_PYTHON):
        print('\n  Перезапуск из виртуального окружения...')
        os.execv(VENV_PYTHON, [VENV_PYTHON] + sys.argv)

    if not step('2. Виртуальное окружение', ensure_venv):
        sys.exit(1)

    if not step('3. Установка зависимостей', install_deps):
        sys.exit(1)

    if not step('4. Проверка .env', ensure_env):
        sys.exit(1)

    if not step('5. Подключение к PostgreSQL', check_postgres):
        print('\n  PostgreSQL не подключён. Возможные причины:')
        print('  - PostgreSQL не установлен (скачайте с postgresql.org)')
        print('  - Неправильный пароль в .env (DB_PASSWORD)')
        print('  - Служба PostgreSQL не запущена')
        sys.exit(1)

    if not step('6. Создание таблиц', init_db):
        sys.exit(1)

    if do_seed:
        if not step('7. Заполнение тестовыми данными', seed_db):
            sys.exit(1)

    if do_csv:
        if not step('8. Экспорт CSV для DataLens', export_csv):
            pass  # не блокируем

    run_app(https=do_https)


if __name__ == '__main__':
    main()
