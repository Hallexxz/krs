# Художественная мастерская

Веб-приложение для продажи картин учеников мастерской и записи на мастер-классы.
Курсовая работа по информационной безопасности, ЮЗГУ, группа ИБ-52б.

---

## Быстрый старт

```bash
# Шаг 0 (один раз): создать пользователя и БД
# (пароль суперпользователя — тот, что вы вводили при установке PostgreSQL)
python scripts/setup_postgres.py --super-password=ВАШ_ПАРОЛЬ_POSTGRES

# Шаг 1: запустить всё (venv → зависимости → таблицы → 5200 записей → CSV → приложение)
python scripts/run_all.py --seed --csv
```

`setup_postgres.py` автоматизирует SQL-инструкцию из раздела ниже — нужен
один раз, повторный запуск безопасен (ничего не ломает).

---

## Установка PostgreSQL (если не установлен)

1. Скачайте PostgreSQL 16/17 для Windows: https://www.postgresql.org/download/windows/
2. Запустите установщик, запомните пароль суперпользователя `postgres` / номер порта 5432
3. Откройте SQL Shell (psql) или pgAdmin и выполните:

```sql
CREATE DATABASE art_workshop;
CREATE USER art_app WITH PASSWORD 'art_app_pass';
GRANT ALL PRIVILEGES ON DATABASE art_workshop TO art_app;
```

4. Убедитесь, что `pg_dump` и `psql` в PATH
   (обычно `C:\Program Files\PostgreSQL\17\bin`)

---

## Настройка конфигурации (.env)

1. Скопируйте `.env.example` в `.env`
2. Сгенерируйте ключи:

```bash
# SECRET_KEY (для подписи cookie):
python -c "import secrets; print(secrets.token_hex(32))"

# DATA_ENC_KEY (для шифрования ПДн):
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

3. Вставьте значения в `.env`
4. Укажите пароль PostgreSQL в `DB_PASSWORD`

---

## Запуск

### Обычный (HTTP, разработка)
```bash
python run.py
```
→ http://127.0.0.1:5000

### С HTTPS (для демонстрации Secure cookie)
```bash
python run.py --https
```
→ https://127.0.0.1:5000
(браузер предупредит о сертификате — это нормально)

### Демо-учётки (после сидинга)
- `admin@artstudio.ru` — администратор (пароль: `Demo!2026`)
- `employee@artstudio.ru` — сотрудник (пароль: `Demo!2026`)
- `client@artstudio.ru` — клиент (пароль: `Demo!2026`)

---

## Заполнение БД тестовыми данными

```bash
# Создать таблицы (если ещё нет)
python scripts/init_db.py

# Заполнить 5200+ записей (история 24 месяца)
python scripts/seed_db.py --fresh

# Выгрузить CSV для DataLens
python scripts/export_datalens_csv.py
```

Файлы CSV появятся в `out/datalens/`.

---

## Yandex DataLens

**Скачивать не нужно** — это облачный сервис на https://datalens.yandex.ru.

1. Зарегистрируйте аккаунт Яндекса (если нет)
2. Войдите на datalens.yandex.ru
3. Создайте подключение «CSV» → загрузите файлы из `out/datalens/`
4. Создайте датасеты и чарты (8–10 диаграмм)
5. Соберите дашборд с фильтрами

Полная инструкция — в `docs/этап_E_объяснение.md`.

---

## Перенос на другой компьютер

### На исходном компьютере
```bash
# 1. Создать дамп БД
python scripts/backup_db.py
# → backup/db_dump.sql + backup/.env.backup

# 2. Скопировать всю папку проекта на флешку
```

### На другом компьютере
1. Установить Python 3.11+ (рекомендуется 3.13)
2. Установить PostgreSQL (см. раздел выше)
3. Восстановить .env (из `backup/.env.backup` или заполнить заново)
4. Выполнить:
```bash
# Восстановить БД из дампа
python scripts/restore_db.py

# Запустить приложение
python scripts/run_all.py
```

---

## Проверка

```bash
# Все проверки (без PostgreSQL)
python scripts/verify_stage1.py    # Каркас и модель данных (8 проверок)
python scripts/verify_stageB.py    # Слой безопасности (10 проверок)
python scripts/verify_stageC.py    # Формы и сервисы (10 проверок)
python scripts/verify_stageD.py    # Маршруты и веб-клиент (10 проверок)
python scripts/verify_stageE.py    # Тестовые данные и CSV (4 проверки)
python scripts/verify_stageF.py    # Усиление защиты — attack-симуляции (10 проверок)
```

---

## Структура проекта

```
krs/
├── .env.example            # образец конфигурации
├── .gitignore
├── requirements.txt        # зависимости (точные версии)
├── run.py                  # запуск приложения (--https для Secure cookie)
├── README.md               # этот файл
│
├── app/                    # код приложения
│   ├── __init__.py         # фабрика create_app()
│   ├── config.py           # конфигурация из .env
│   ├── extensions.py       # db, bcrypt, login_manager, csrf
│   ├── models/             # 10 таблиц (SQLAlchemy ORM)
│   ├── security/           # аудит, пароли, сессии, rate-limit, RBAC, шифрование
│   ├── forms/              # WTF-формы с валидаторами
│   ├── services/           # бизнес-логика (FOR UPDATE, шифрование, аудит)
│   ├── routes/             # 5 blueprint'ов: main, auth, cabinet, shop, staff
│   ├── templates/          # 22 HTML-шаблона (Jinja2, autoescape)
│   └── static/             # CSS + JS (без внешних CDN)
│
├── sql/
│   ├── schema.sql          # справочный DDL
│   └── datalens_roles.sql  # витрины + роль datalens_ro
│
├── scripts/
│   ├── setup_postgres.py       # создать пользователя+БД+роль (один раз, от суперпользователя)
│   ├── diag_postgres.py        # диагностика подключения к PostgreSQL
│   ├── init_db.py              # создание таблиц
│   ├── seed_db.py              # 5200+ записей (--fresh для перезаливки)
│   ├── export_datalens_csv.py  # CSV для DataLens
│   ├── dump_schema.py          # генерация DDL из моделей
│   ├── backup_db.py            # дамп БД (pg_dump) — для переноса
│   ├── restore_db.py           # восстановление из дампа (psql)
│   ├── run_all.py              # единый запуск всех систем
│   └── verify_stage*.py        # 6 скриптов проверки (51 проверка)
│
├── docs/                   # документация и объяснения
│   ├── этап_A_объяснение.md  # каркас и модель данных
│   ├── этап_B_объяснение.md  # слой безопасности
│   ├── этап_C_объяснение.md  # формы и сервисы
│   ├── этап_D_объяснение.md  # маршруты и веб-клиент
│   ├── этап_E_объяснение.md  # тестовые данные и DataLens
│   ├── этап_F_объяснение.md  # усиление защиты
│   └── этап_G_объяснение.md  # миграция и документация
│
├── backup/                 # дамп БД (создаётся backup_db.py)
├── out/                    # CSV для DataLens (создаётся export_datalens_csv.py)
└── instance/               # SSL-сертификаты (для --https)
```

---

## Технологии

| Компонент | Технология |
|---|---|
| Язык | Python 3.13 |
| Web-фреймворк | Flask |
| База данных | PostgreSQL |
| ORM | Flask-SQLAlchemy (параметризованные запросы) |
| Хеширование паролей | Flask-Bcrypt (Bcrypt, 12 раундов) |
| Шифрование ПДн | cryptography (Fernet, AES-128) |
| Сессии | Flask-Login (серверные, в БД) |
| CSRF-защита | Flask-WTF (CSRFProtect) |
| Формы | Flask-WTF (FlaskForm + валидаторы) |
| Дашборд | Yandex DataLens (CSV) |

---

## Безопасность

- **Хеширование паролей:** Bcrypt (12 раундов, автоматическая соль)
- **Шифрование ПДн:** Fernet «на лету» (телефон, документ, номер карты)
- **CSRF-защита:** токен во всех формах + CSRFError handler
- **Контроль доступа:** @roles_required, @admin_required, owner check
- **Защита от перебора:** блокировка учётки (5/15 мин) + IP-лимит (20/10 мин)
- **Серверные сессии:** отзыв, idle 30 мин, absolute 24 ч
- **Защита транзакций:** SELECT … FOR UPDATE (двойная продажа)
- **Журнал аудита:** все события безопасности
- **Cookie:** HttpOnly, SameSite=Lax, Secure (в HTTPS-режиме)
