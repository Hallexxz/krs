#!/usr/bin/env python
"""
Верификация этапа A — каркас и модель данных.

Проверяет БЕЗ подключения к PostgreSQL:
  1. Импорт всех моделей
  2. configure_mappers() — корректность связей
  3. Наличие всех 10 таблиц в метаданных
  4. Fernet round-trip: шифрование → расшифровка → маскировка
  5. validate_config() ловит отсутствующие переменные
  6. create_app(TestConfig) работает
  7. Все ПДн-поля используют EncryptedText

Запуск:
    python scripts/verify_stage1.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    results = []

    # --- 1. Импорт моделей ---
    try:
        from app import create_app, TestConfig
        from app.extensions import db
        from app.models import (
            User, UserSession, AuditLog, Author, Painting,
            MasterClass, Enrollment, Order, OrderItem, Payment,
        )
        results.append(('[OK]', 'Импорт всех 10 моделей'))
    except Exception as exc:
        results.append(('[FAIL]', f'Импорт моделей: {exc}'))
        print_results(results)
        sys.exit(1)

    # --- 2. configure_mappers ---
    try:
        from sqlalchemy.orm import configure_mappers
        configure_mappers()
        results.append(('[OK]', 'configure_mappers() — связи корректны'))
    except Exception as exc:
        results.append(('[FAIL]', f'configure_mappers(): {exc}'))

    # --- 3. 10 таблиц ---
    app = create_app(TestConfig)
    with app.app_context():
        tables = sorted(db.metadata.tables.keys())
        expected = sorted([
            'users', 'user_sessions', 'audit_logs', 'authors', 'paintings',
            'master_classes', 'enrollments', 'orders', 'order_items', 'payments',
        ])
        if tables == expected:
            results.append(('[OK]', f'Все 10 таблиц: {", ".join(tables)}'))
        else:
            missing = set(expected) - set(tables)
            extra = set(tables) - set(expected)
            msg = f'Несоответствие. Нет: {missing}. Лишние: {extra}' if missing or extra else '??'
            results.append(('[FAIL]', f'Таблицы: {msg}'))

    # --- 4. Fernet round-trip ---
    try:
        from app.security.crypto import encrypt, decrypt, mask_phone, mask_card

        plaintext = '+79991234567'
        ciphertext = encrypt(plaintext)
        assert ciphertext is not None, 'Шифртекст — None'
        assert ciphertext != plaintext, 'Шифртекст совпадает с открытым текстом!'
        assert len(ciphertext) > 50, f'Шифртекст подозрительно короткий: {len(ciphertext)}'
        decrypted = decrypt(ciphertext)
        assert decrypted == plaintext, f'Расшифровка ({decrypted}) != оригинал ({plaintext})'

        phone_mask = mask_phone(plaintext)
        assert '4567' in phone_mask, f'Маска телефона не содержит последние 4: {phone_mask}'
        assert '•••' in phone_mask, f'Маска телефона не скрывает цифры: {phone_mask}'

        card_mask = mask_card('4111111111111111')
        assert '1111' in card_mask, f'Маска карты не содержит последние 4: {card_mask}'
        assert '4111' not in card_mask.replace('**** **** **** ', ''), \
            f'Маска карты раскрывает первые цифры: {card_mask}'

        results.append(('[OK]', 'Fernet: шифрование, расшифровка, маскировка телефона и карты'))
    except Exception as exc:
        results.append(('[FAIL]', f'Fernet: {exc}'))

    # --- 5. validate_config ---
    try:
        from app.config import validate_config
        # Сохраняем и удаляем переменные
        saved = {}
        for key in ['SECRET_KEY', 'DATA_ENC_KEY', 'DB_PASSWORD']:
            saved[key] = os.environ.get(key)
            os.environ.pop(key, None)

        try:
            validate_config()
            results.append(('[FAIL]', 'validate_config() должен был вызвать RuntimeError'))
        except RuntimeError:
            results.append(('[OK]', 'validate_config() ловит отсутствующие переменные'))
        finally:
            # Восстанавливаем
            for key, val in saved.items():
                if val is not None:
                    os.environ[key] = val
    except Exception as exc:
        results.append(('[FAIL]', f'validate_config(): {exc}'))

    # --- 6. create_app ---
    try:
        app2 = create_app(TestConfig)
        assert app2 is not None
        assert app2.config['TESTING'] is True
        results.append(('[OK]', 'create_app(TestConfig) работает'))
    except Exception as exc:
        results.append(('[FAIL]', f'create_app(): {exc}'))

    # --- 7. EncryptedText на ПДн-полях ---
    try:
        from app.security.types import EncryptedText
        encrypted_fields = []
        for table_name, table in db.metadata.tables.items():
            for col in table.columns:
                if isinstance(col.type, EncryptedText):
                    encrypted_fields.append(f'{table_name}.{col.name}')
        expected_enc = [
            'users.phone_enc',
            'users.document_number_enc',
            'payments.card_number_enc',
            'payments.card_holder_enc',
        ]
        missing_enc = [f for f in expected_enc if f not in encrypted_fields]
        if missing_enc:
            results.append(('[FAIL]', f'Не зашифрованы: {missing_enc}'))
        else:
            results.append(('[OK]', f'Зашифрованные ПДн-поля: {", ".join(sorted(encrypted_fields))}'))
    except Exception as exc:
        results.append(('[FAIL]', f'Инвентаризация зашифрованных полей: {exc}'))

    # --- 8. CHECK-ограничения ---
    try:
        checks = []
        for table_name, table in db.metadata.tables.items():
            for constraint in table.constraints:
                if constraint.__class__.__name__ == 'CheckConstraint':
                    checks.append(f'{table_name}.{constraint.name}')
        if len(checks) >= 10:
            results.append(('[OK]', f'CHECK-ограничений: {len(checks)} (роли, статусы, цены, остатки)'))
        else:
            results.append(('[WARN]', f'CHECK-ограничений мало: {len(checks)} (ожидалось ≥10)'))
    except Exception as exc:
        results.append(('[FAIL]', f'CHECK-ограничения: {exc}'))

    print_results(results)


def print_results(results):
    print()
    print('=' * 60)
    print('  ВЕРИФИКАЦИЯ ЭТАПА A — Каркас и модель данных')
    print('=' * 60)
    for status, msg in results:
        print(f'  {status}  {msg}')
    print('=' * 60)

    fails = [r for r in results if r[0] == '[FAIL]']
    warns = [r for r in results if r[0] == '[WARN]']

    if fails:
        print(f'  ИТОГ: {len(fails)} ошибок, {len(warns)} предупреждений из {len(results)} проверок')
        sys.exit(1)
    elif warns:
        print(f'  ИТОГ: {len(warns)} предупреждений из {len(results)} проверок (ошибок нет)')
        sys.exit(0)
    else:
        print(f'  ИТОГ: все {len(results)} проверок пройдены успешно')
        sys.exit(0)


if __name__ == '__main__':
    main()
