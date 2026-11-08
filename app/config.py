"""
Конфигурация приложения.

Все секреты читаются из переменных окружения (.env).
validate_config() проверяет обязательные переменные при старте.
"""
import os
from datetime import timedelta
from dotenv import load_dotenv
from cryptography.fernet import Fernet

load_dotenv()


class Config:
    """Основная конфигурация (читается из .env)."""

    # --- Flask ---
    SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-insecure-change-me')
    APP_ENV = os.environ.get('APP_ENV', 'dev')
    DEBUG = APP_ENV == 'dev'

    # --- База данных PostgreSQL ---
    DB_HOST = os.environ.get('DB_HOST', 'localhost')
    DB_PORT = os.environ.get('DB_PORT', '5432')
    DB_NAME = os.environ.get('DB_NAME', 'art_workshop')
    DB_USER = os.environ.get('DB_USER', 'art_app')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', 'art_app_pass')
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        # Явно указываем драйвер psycopg2:
        # в SQLAlchemy 2.x postgresql:// по умолчанию ищет psycopg (3-й версии),
        # а у нас установлен psycopg2-binary
        f'postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}',
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_pre_ping': True,
        'pool_size': 10,
        'max_overflow': 20,
    }

    # --- Bcrypt (хеширование паролей) ---
    BCRYPT_LOG_ROUNDS = int(os.environ.get('BCRYPT_LOG_ROUNDS', '12'))

    # --- Шифрование ПДн (Fernet) ---
    DATA_ENC_KEY = os.environ.get('DATA_ENC_KEY', '')

    # --- Cookie и сессии ---
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = APP_ENV == 'prod'
    SESSION_COOKIE_NAME = 'awsid'
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    SESSION_ABSOLUTE_LIFETIME = timedelta(hours=24)

    # --- CSRF ---
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 1800  # 30 минут — совпадает со временем жизни сессии

    # --- Защита от перебора паролей ---
    LOCKOUT_MAX_ATTEMPTS = int(os.environ.get('LOCKOUT_MAX_ATTEMPTS', '5'))
    LOCKOUT_WINDOW_MINUTES = int(os.environ.get('LOCKOUT_WINDOW_MINUTES', '15'))
    RATELIMIT_IP_MAX = int(os.environ.get('RATELIMIT_IP_MAX', '20'))
    RATELIMIT_IP_WINDOW_MINUTES = int(os.environ.get('RATELIMIT_IP_WINDOW_MINUTES', '10'))

    # --- Ограничение размера запроса ---
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 МБ

    # --- Сидинг ---
    SEED_DEMO_PASSWORD = os.environ.get('SEED_DEMO_PASSWORD', 'Demo!2026')


class TestConfig(Config):
    """Конфигурация для тестов и проверки — без .env и без PostgreSQL."""

    TESTING = True
    SECRET_KEY = 'test-secret-key-for-smoke-tests'
    DATA_ENC_KEY = Fernet.generate_key().decode()
    SQLALCHEMY_DATABASE_URI = 'sqlite:///:memory:'
    # StaticPool: одно соединение для in-memory SQLite
    # (иначе drop_all/create_all работают на разных БД)
    from sqlalchemy.pool import StaticPool
    SQLALCHEMY_ENGINE_OPTIONS = {
        'poolclass': StaticPool,
    }
    WTF_CSRF_ENABLED = False
    APP_ENV = 'test'


def validate_config():
    """
    Проверка обязательных переменных окружения.

    Вызывает RuntimeError с понятным списком отсутствующих переменных.
    Это «fail-fast» — приложение не запустится с неполной конфигурацией.
    """
    errors = []
    sk = os.environ.get('SECRET_KEY', '')
    if not sk or sk == 'dev-insecure-change-me':
        errors.append(
            'SECRET_KEY не задан или содержит значение по умолчанию. '
            'Сгенерируйте: python -c "import secrets; print(secrets.token_hex(32))"'
        )
    if not os.environ.get('DATA_ENC_KEY'):
        errors.append(
            'DATA_ENC_KEY не задан. '
            'Сгенерируйте: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"'
        )
    if not os.environ.get('DB_PASSWORD'):
        errors.append('DB_PASSWORD не задан (пароль пользователя PostgreSQL)')
    if errors:
        raise RuntimeError(
            'Ошибки конфигурации (.env):\n  - ' +
            '\n  - '.join(errors) +
            '\n\nЗаполните .env по образцу .env.example'
        )
