#!/usr/bin/env python
"""
Генерация DDL-схемы из SQLAlchemy-моделей.

Сравнивает сущности, объявленные в коде (models/*.py), с sql/schema.sql.
Запуск:
    python scripts/dump_schema.py

Не требует подключения к PostgreSQL — работает только с метаданными.
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app, TestConfig
from app.extensions import db
from sqlalchemy.schema import CreateTable, CreateIndex
from sqlalchemy.dialects import postgresql


def dump_schema():
    app = create_app(TestConfig)
    with app.app_context():
        from app import models  # noqa: F401 — регистрация моделей

        dialect = postgresql.dialect()
        lines = []
        lines.append('-- Автоматически сгенерировано из SQLAlchemy-моделей')
        lines.append('-- Источник правды: app/models/*.py')
        lines.append('-- Файл sql/schema.sql — справочный DDL, поддерживается в соответствии с моделями')
        lines.append('')

        tables = sorted(db.metadata.tables.values(), key=lambda t: t.name)

        for table in tables:
            lines.append(f'-- Table: {table.name}')
            ddl = str(
                CreateTable(table).compile(dialect=dialect)
            )
            lines.append(ddl.rstrip(';'))
            lines.append(';')
            lines.append('')

        # Индексы (кроме первичных ключей и автоматически создаваемых при UNIQUE)
        for table in tables:
            for index in table.indexes:
                ddl = str(
                    CreateIndex(index).compile(dialect=dialect)
                )
                lines.append(str(ddl))
                lines.append(';')
                lines.append('')

        output = '\n'.join(lines)

        # Запись в файл
        out_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            'sql', 'schema_generated.sql',
        )
        with open(out_path, 'w', encoding='utf-8') as f:
            f.write(output)

        print(f'[OK] DDL записан в {out_path}')
        print(f'  Таблиц: {len(tables)}')

        # Сводка
        print('\n  Сводка таблиц:')
        for table in tables:
            cols = len(table.columns)
            encrypted = sum(
                1 for c in table.columns
                if c.type.__class__.__name__ == 'EncryptedText'
            )
            note = f' ({encrypted} зашифрованных полей)' if encrypted else ''
            print(f'    {table.name}: {cols} колонок{note}')


if __name__ == '__main__':
    dump_schema()
