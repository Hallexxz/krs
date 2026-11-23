"""
EncryptedText — тип SQLAlchemy для прозрачного шифрования полей в БД.

При записи в БД: значение шифруется (Fernet).
При чтении из БД: значение расшифровывается.

Это и есть «шифрование на лету» — требование этапа 3.
Модели просто объявляют колонку как EncryptedText,
а вся работа со шифрованием происходит автоматически.
"""
from sqlalchemy.types import TypeDecorator, Text
from app.security.crypto import encrypt, decrypt


class EncryptedText(TypeDecorator):
    """
    Тип колонки: TEXT в PostgreSQL, но значение шифруется
    при записи и расшифровывается при чтении.

    Используется для ПДн: телефоны, документы, номера карт.
    """
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        """Вызывается при INSERT/UPDATE — шифрует значение."""
        if value is None:
            return None
        return encrypt(value)

    def process_result_value(self, value, dialect):
        """Вызывается при SELECT — расшифровывает значение."""
        if value is None:
            return None
        return decrypt(value)
