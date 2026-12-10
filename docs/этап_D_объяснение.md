# Этап D — Объяснение для защиты работы

> Маршруты и веб-клиент: страницы, формы, каталог, корзина, кабинет.

---

## Что сделано на этапе D

Создан **веб-интерфейс** — все страницы, которые видит пользователь в браузере.
Теперь приложение полностью работает (с PostgreSQL): можно регистрироваться,
просматривать каталог, добавлять картины в корзину, оформлять заказы,
оплачивать, записываться на мастер-классы, управлять каталогом.

---

## Новые файлы (28 штук)

### Маршруты (6 файлов)
```
app/routes/
├── main.py       ← главная, каталог, детали, МК, о проекте
├── auth.py       ← регистрация, вход, выход
├── cabinet.py    ← личный кабинет: профиль, заказы, записи, пароль
├── shop.py       ← корзина, оформление, оплата, успех
├── staff.py      ← CRUD картин и МК, группа, запись
└── __init__.py   ← экспорт blueprint'ов
```

### Шаблоны (20 файлов)
```
app/templates/
├── base.html                  ← главный layout (навигация, флеш, footer)
├── macros/forms.html          ← макрос рендеринга полей формы
├── errors/ 400, 403, 404, 500 ← страницы ошибок
├── main/ index, catalog, painting_detail, classes, class_detail, about
├── auth/ register, login
├── cabinet/ index, orders, order_detail, enrollments, profile, password
├── shop/ cart, checkout, payment, success
└── staff/ paintings, painting_form, classes, class_form, group
```

### Статика (2 файла)
```
app/static/
├── css/style.css   ← минималистичный CSS (без внешних CDN)
└── js/app.js       ← ванильный JS (confirm, подсчёт корзины, CSRF из meta)
```

### Обновлено
- `app/__init__.py` — регистрация blueprint'ов, error handlers,
  шаблонные фильтры (`format_price`, `format_date`, `status_label`),
  контекстные процессоры (`cart_count`, `csrf_meta_token`)

---

## За что отвечает каждый файл

### `app/__init__.py` (обновлён)

**Что добавлено:**
1. **Регистрация 5 blueprint'ов** — `main`, `auth`, `cabinet`, `shop`, `staff`.
   Blueprint — это группа маршрутов (URL-адресов), объединённых по зоне.
2. **Error handlers** — при ошибке 400/403/404/500 показывается красивая
   страница вместо стандартного текста Flask.
3. **Шаблонные фильтры**:
   - `format_price` — `5000.00` → `5 000 ₽`
   - `format_date` — ISO timestamp → `19.12.2026 14:30`
   - `status_label` — `on_sale` → `В продаже`, `paid` → `Оплачен`
4. **Контекстные процессоры** — `cart_count` (число в корзине, для бейджа
   в навигации) и `csrf_meta_token` (CSRF-токен в `<meta>` для Postman/JS).

---

### `routes/main.py` — публичные страницы

| URL | Что делает |
|---|---|
| `/` | Главная: витрина (8 картин) + ближайшие МК (4) |
| `/catalog` | Каталог с пагинацией (12/стр), фильтром, сортировкой |
| `/catalog/<id>` | Детальная страница картины |
| `/classes` | Расписание мастер-классов |
| `/classes/<id>` | Детальная страница МК |
| `/about` | О проекте: функции, безопасность, технологии |

---

### `routes/auth.py` — аутентификация

| URL | Что делает |
|---|---|
| `/auth/register` | POST → `register_user()` → redirect на login |
| `/auth/login` | POST → `authenticate_user()` → redirect (с `is_safe_url` для `next`) |
| `/auth/logout` | `logout_current_user()` → redirect на главную |

**Защита от open redirect:** параметр `?next=/cabinet` проверяется
через `is_safe_url()` — принимаются только относительные пути.

---

### `routes/cabinet.py` — личный кабинет

| URL | Защита | Что делает |
|---|---|---|
| `/cabinet` | `@login_required` | Сводка: последние заказы + записи |
| `/cabinet/orders` | `@login_required` | Все заказы с пагинацией |
| `/cabinet/orders/<id>` | `@login_required` + owner check | Детали заказа (только свой) |
| `/cabinet/enrollments` | `@login_required` | Записи на МК |
| `/cabinet/profile` | `@login_required` | Редактирование профиля |
| `/cabinet/password` | `@login_required` | Смена пароля |

**Owner check:** в `order_detail` проверяется `order.user_id == current_user.id`.
Чужой заказ → redirect. (Полноценный декоратор `@owner_or_admin` — этап F.)

---

### `routes/shop.py` — магазин

| URL | Защита | Что делает |
|---|---|---|
| `/cart` | `@login_required` | Просмотр корзины |
| `/cart/add` | `@login_required` | POST → добавить в корзину |
| `/cart/update/<id>` | `@login_required` | POST → изменить количество |
| `/cart/remove/<id>` | `@login_required` | Удалить из корзины |
| `/checkout` | `@login_required` | POST → `checkout()` → redirect на оплату |
| `/pay/<id>` | `@login_required` + owner | POST → `process_payment()` |
| `/success/<id>` | `@login_required` + owner | Страница успеха |
| `/orders/<id>/cancel` | `@login_required` + owner | POST → `cancel_order()` |

---

### `routes/staff.py` — сотрудник/админ

| URL | Защита | Что делает |
|---|---|---|
| `/staff/paintings` | `@login_required` | Список картин |
| `/staff/paintings/new` | `@login_required` | Создание картины |
| `/staff/paintings/<id>/edit` | `@login_required` | Редактирование |
| `/staff/paintings/<id>/archive` | `@login_required` | Снять с продажи |
| `/staff/classes` | `@login_required` | Список МК |
| `/staff/classes/new` | `@login_required` | Создание МК |
| `/staff/classes/<id>/edit` | `@login_required` | Редактирование МК |
| `/staff/classes/<id>/group` | `@login_required` | Список группы |
| `/staff/classes/<id>/attendance` | `@login_required` | Отметка посещения |
| `/staff/enroll/<id>` | `@login_required` | Запись на МК |

**Важно:** на этапе D маршруты `/staff/*` защищены только `@login_required`.
Ролевые декораторы (`@staff_required`, `@admin_required`) применяются
на этапе F. Это сознательное решение — см. допущение в плане этапа F.

---

### `templates/base.html` — главный layout

**Что делает:** каркас всех страниц:
- `<meta name="csrf-token">` — CSRF-токен для Postman и JS
- Навигация по ролям (Сотрудник/Админ видит «Управление»)
- Бейдж корзины (число товаров)
- Flash-сообщения (success/danger/info/warning)
- Footer с информацией о проекте

---

### `static/css/style.css` — стили

**Что делает:** минималистичный CSS без внешних зависимостей:
- CSS Grid для каталога (адаптивная сетка карточек)
- Статусные бейджи (цвета по статусу: зелёный = в продаже, красный = продан)
- Формы, таблицы, пагинация, флеш-сообщения
- Адаптивность: на мобильном навигация и сетка перестраиваются

**Почему без Bootstrap/Tailwind:** запрет на неперечисленные инструменты.
Собственный CSS — ноль внешних зависимостей, работает без интернета.

---

### `static/js/app.js` — JavaScript

**Что делает:** минимум ванильного JS (без внешних библиотек):
- `data-confirm` — подтверждение перед удалением
- `updateCartTotal()` — подсчёт суммы корзины (только для UI;
  сервер всегда пересчитывает из БД)
- `getCsrfToken()` — чтение токена из `<meta>` (для AJAX, если понадобится)

---

## Как требования реализованы

### Этап 2: РАЗРАБОТКА БАЗОВОГО ФУНКЦИОНАЛА

| Требование | Где реализовано |
|---|---|
| Веб-клиент | `templates/` (20 страниц) + `static/` |
| Создание заявок | `routes/shop.py` → `checkout()` |
| Просмотр каталога | `routes/main.py` → `catalog()` |
| Личный кабинет | `routes/cabinet.py` |
| Параметризованные запросы (ORM) | Все маршруты вызывают сервисы из этапа C |
| CSRF во всех формах | `FlaskForm` + `form.hidden_tag()` в каждом шаблоне |
| Cookie HttpOnly/Secure/SameSite | `config.py` (этап A) |

### Аспект ИБ: «предотвращение CSRF при публикации работ»

| Мера | Где |
|---|---|
| CSRFProtect включён | `app/__init__.py` → `csrf.init_app(app)` |
| Токен в каждой форме | `form.hidden_tag()` в шаблонах |
| Токен в meta-теге | `base.html` → `<meta name="csrf-token">` |
| Форма публикации картины | `staff/painting_form.html` → `{{ form.hidden_tag() }}` |

---

## Результат верификации

```
  [OK]  Blueprint'ы: main, auth, cabinet, shop, staff
  [OK]  Главные страницы: /, /catalog, /classes, /about → 200
  [OK]  Auth: /auth/login, /auth/register → 200
  [OK]  Без входа: /cabinet, /cart → redirect на /auth/login
  [OK]  404: несуществующая страница → 404
  [OK]  Регистрация: POST → пользователь создан, хеш $2b$
  [OK]  Вход: POST → redirect (успешная аутентификация)
  [OK]  Кабинет после входа → 200, имя пользователя в HTML
  [OK]  Каталог: 5 картин отображаются
  [OK]  Детали картины: страница 200, название и автор в HTML
  ИТОГ: все 10 проверок пройдены успешно
```

Регрессия: A (8/8), B (10/10), C (10/10) — **все 38 проверок** проходят.

---

## Ключевые понятия для защиты

**«Blueprint»** — модуль маршрутов. Вместо одного файла со всеми URL,
маршруты разделены по зонам: `main` (публичные), `auth` (вход/выход),
`cabinet` (личный кабинет), `shop` (магазин), `staff` (управление).
Это упрощает поддержку и точечно добавлять защиту (этап F).

**«Шаблонный фильтр»** — функция, которая преобразует данные для отображения.
Например, `{{ price|format_price }}` превращает `5000.00` в `5 000 ₽`.
Без фильтра в шаблоне была бы логика форматирования, что нарушает
разделение ответственности.

**«Контекстный процессор»** — функция, которая передаёт данные во все
шаблоны автоматически. `cart_count` доступен в каждом шаблоне без
явной передачи из каждого маршрута.

**«Autoescape»** — автоматическое экранирование HTML в Jinja2.
Если пользователь введёт `<script>alert(1)</script>` в название картины,
в HTML оно появится как `&lt;script&gt;` — скрипт не выполнится.
Это защита от XSS (проверяется на этапе 4).
