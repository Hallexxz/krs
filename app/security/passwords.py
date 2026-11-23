"""
Политика паролей и хеширование (bcrypt).

Функции:
  - hash_password(password) → хеш (60 символов, формат $2b$12$...)
  - check_password(password, hash) → True/False
  - validate_password(password) → список ошибок (пустой = пароль надёжный)

Политика:
  - длина 8–72 байта (72 — ограничение bcrypt)
  - минимум одна буква и одна цифра
  - не входит в список ~200 частых паролей
"""
import os
from app.extensions import bcrypt

# Кэш списка частых паролей
_common_passwords = None


def _load_common_passwords():
    """Загрузить список частых паролей (один раз, с кэшированием)."""
    global _common_passwords
    if _common_passwords is None:
        path = os.path.join(os.path.dirname(__file__), 'common_passwords.txt')
        try:
            with open(path, 'r', encoding='utf-8') as f:
                _common_passwords = set(
                    line.strip().lower() for line in f if line.strip()
                )
        except FileNotFoundError:
            _common_passwords = set()
    return _common_passwords


def hash_password(password):
    """
    Захешировать пароль алгоритмом bcrypt.
    Количество раундов берётся из конфигурации (BCRYPT_LOG_ROUNDS, по умолчанию 12).

    Возвращает строку длиной 60 символов: $2b$12$...
    Соль генерируется автоматически (встроена в хеш).
    """
    if not password:
        raise ValueError('Пароль не может быть пустым')
    return bcrypt.generate_password_hash(password).decode('utf-8')


def check_password(password, password_hash):
    """
    Проверить пароль против хеша.
    Использует constant-time сравнение (через bcrypt.checkpw).
    """
    if not password or not password_hash:
        return False
    try:
        return bcrypt.check_password_hash(password_hash, password)
    except Exception:
        return False


def validate_password(password):
    """
    Проверить пароль по политике.
    Возвращает список строк-ошибок (пустой список = пароль надёжный).
    """
    errors = []

    if not password:
        errors.append('Пароль обязателен')
        return errors

    # Длина
    if len(password) < 8:
        errors.append('Пароль должен содержать не менее 8 символов')

    # Ограничение bcrypt: пароль обрезается до 72 байт
    if len(password.encode('utf-8')) > 72:
        errors.append('Пароль не должен превышать 72 байта (ограничение bcrypt)')

    # Сложность: хотя бы одна буква и одна цифра
    if not any(c.isalpha() for c in password):
        errors.append('Пароль должен содержать хотя бы одну букву')
    if not any(c.isdigit() for c in password):
        errors.append('Пароль должен содержать хотя бы одну цифру')

    # Проверка по списку частых паролей
    if is_common_password(password):
        errors.append('Этот пароль слишком часто используется — выберите другой')

    return errors


def is_common_password(password):
    """Проверить, входит ли пароль в список частых."""
    if not password:
        return False
    common = _load_common_passwords()
    return password.lower() in common
