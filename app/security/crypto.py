"""
Шифрование персональных данных (Fernet).

Fernet — симметричное шифрование AES-128-CBC + HMAC-SHA256.
Ключ хранится в .env (DATA_ENC_KEY), отдельный от SECRET_KEY.

Используется для шифрования «на лету»: данные шифруются перед
записью в БД и расшифровываются при чтении.
"""
from cryptography.fernet import Fernet

# Модульный экземпляр Fernet — инициализируется в create_app()
_fernet = None


def init_crypto(app):
    """
    Инициализация шифрования при старте приложения.
    Вызывается из create_app(). Ключ берётся из конфигурации.
    """
    global _fernet
    key = app.config.get('DATA_ENC_KEY', '')
    if not key:
        raise RuntimeError(
            'DATA_ENC_KEY не задан в .env.\n'
            'Сгенерируйте: python -c "from cryptography.fernet import Fernet; '
            'print(Fernet.generate_key().decode())"'
        )
    try:
        key_bytes = key.encode('utf-8') if isinstance(key, str) else key
        _fernet = Fernet(key_bytes)
    except Exception as exc:
        raise RuntimeError(f'Некорректный DATA_ENC_KEY: {exc}')


def encrypt(value):
    """
    Зашифровать строку → вернуть ciphertext (строка base64).
    Если value is None — возвращает None (поле остаётся пустым).
    """
    if value is None:
        return None
    if _fernet is None:
        raise RuntimeError('Шифрование не инициализировано — вызовите init_crypto(app)')
    plaintext = str(value).encode('utf-8')
    return _fernet.encrypt(plaintext).decode('utf-8')


def decrypt(value):
    """
    Расшифровать ciphertext → вернуть исходную строку.
    Если value is None — возвращает None.
    """
    if value is None:
        return None
    if _fernet is None:
        raise RuntimeError('Шифрование не инициализировано')
    ciphertext = value.encode('utf-8') if isinstance(value, str) else value
    return _fernet.decrypt(ciphertext).decode('utf-8')


def mask_phone(phone):
    """
    Маскировка телефона для UI и логов: +7 ••• ••• 1234
    Открыто — только последние 4 цифры.
    """
    if not phone or len(phone) < 4:
        return '•••'
    return f'+7 ••• ••• {phone[-4:]}'


def mask_card(card_number):
    """
    Маскировка номера карты: **** **** **** 1234
    Открыто — только последние 4 цифры (для аналитики и UI).
    """
    if not card_number or len(card_number) < 4:
        return '****'
    return f'**** **** **** {card_number[-4:]}'
