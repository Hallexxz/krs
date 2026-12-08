#!/usr/bin/env python
"""
Заполнение БД тестовыми данными.

Объёмы (история 24 месяца):
  - users:          ~120 (client/employee/admin + 3 демо-учётки)
  - authors:        ~300
  - paintings:      5200+  ← ОСНОВНАЯ таблица (≥5000)
  - master_classes: ~200
  - enrollments:    ~1200
  - orders:         ~1500
  - order_items:    ~3000
  - payments:       по числу оплаченных заказов

Запуск:
    python scripts/seed_db.py           — безопасный режим (не трогает существующие)
    python scripts/seed_db.py --fresh   — полная перезаливка (TRUNCATE + генерация)

Идемпотентность: --fresh можно запускать многократно.
"""
import sys
import os
import random
import uuid
from datetime import datetime, timezone, timedelta
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SEED = 2026
random.seed(SEED)

# --- Данные для генерации ---
FIRST_NAMES_M = ['Иван', 'Пётр', 'Алексей', 'Дмитрий', 'Сергей', 'Андрей', 'Михаил',
                 'Николай', 'Артём', 'Владимир', 'Павел', 'Роман', 'Егор', 'Кирилл',
                 'Тимур', 'Денис', 'Максим', 'Олег', 'Антон', 'Игорь']
FIRST_NAMES_F = ['Анна', 'Мария', 'Елена', 'Ольга', 'Татьяна', 'Ирина', 'Светлана',
                 'Наталья', 'Юлия', 'Екатерина', 'Алина', 'Виктория', 'Дарья', 'Полина',
                 'София', 'Алиса', 'Валерия', 'Кристина', 'Маргарита', 'Анастасия']
LAST_NAMES = ['Иванов', 'Петров', 'Сидоров', 'Смирнов', 'Кузнецов', 'Попов', 'Васильев',
              'Соколов', 'Михайлов', 'Новиков', 'Фёдоров', 'Морозов', 'Волков', 'Алексеев',
              'Лебедев', 'Семёнов', 'Егоров', 'Павлов', 'Козлов', 'Степанов', 'Николаев',
              'Орлов', 'Андреев', 'Макаров', 'Никитин', 'Захаров']
STYLES = ['Масло', 'Акварель', 'Графика', 'Акрил', 'Пастель', 'Тушь', 'Гуашь',
          'Темпера', 'Сангина', 'Сепия', 'Карандаш', 'Коллаж']
TECHNIQUES = ['Пейзаж', 'Портрет', 'Натюрморт', 'Абстракция', 'Городской пейзаж',
              'Марина', 'Анималистика', 'Батик', 'Флористика', 'Жанровая сцена']
TITLES = ['Закат над рекой', 'Утренний свет', 'Старый город', 'Цветы в вазе',
          'Тишина', 'Морской бриз', 'Осенний лес', 'Зимний вечер', 'Городские огни',
          'Полевые цветы', 'Горы в тумане', 'Одинокое дерево', 'Деревенский дом',
          'Набережная', 'Старый мост', 'Летний день', 'Вечерний парк', 'Берег моря',
          'Краски осени', 'Первый снег', 'Тёплый вечер', 'Лесная тропинка',
          'Озеро в горах', 'Старая улочка', 'Памятник архитектуры', 'Заросли',
          'Морской пейзаж', 'Городская крыша', 'Портрет незнакомки', 'Свежий ветер']
CLASS_TITLES = ['Рисование маслом', 'Акварель для начинающих', 'Портретная живопись',
                'Пленэрная практика', 'Графика и тушь', 'Коллаж и аппликация',
                'Основы композиции', 'Цвет и свет', 'Абстракция', 'Натюрморт',
                'Пейзаж акварелью', 'Рисование пастелью', 'Скетчинг', 'Ботаническая иллюстрация']
INSTRUCTORS = ['Мария Соколова', 'Иван Петров', 'Елена Кузнецова', 'Анна Морозова',
               'Дмитрий Волков', 'Ольга Лебедева', 'Сергей Михайлов', 'Ирина Новикова']
ROOMS = ['Студия 1', 'Студия 2', 'Мастерская А', 'Зал 3', 'Атриум', 'Лофт']
DOCUMENT_TYPES = ['passport', 'inn', 'snils']


def generate_phone():
    return f'+7{random.randint(900, 999)}{random.randint(1000000, 9999999)}'


def generate_card_number():
    return ''.join(str(random.randint(0, 9)) for _ in range(16))


def decline_female_surname(surname):
    """Склонение русской фамилии в женский род."""
    if surname.endswith('ский'):
        return surname[:-3] + 'ская'
    if surname.endswith('ый'):
        return surname[:-2] + 'ая'
    if surname.endswith('ов'):
        return surname[:-2] + 'ова'
    if surname.endswith('ев'):
        return surname[:-2] + 'ева'
    if surname.endswith('ин'):
        return surname[:-2] + 'ина'
    if surname.endswith('ын'):
        return surname[:-2] + 'ына'
    return surname  # не склоняется


def generate_full_name():
    if random.random() < 0.5:
        return f'{random.choice(FIRST_NAMES_M)} {random.choice(LAST_NAMES)}'
    last = decline_female_surname(random.choice(LAST_NAMES))
    return f'{random.choice(FIRST_NAMES_F)} {last}'


def seed(fresh=False):
    from app import create_app
    from app.extensions import db
    from app.models.user import User
    from app.models.catalog import Author, Painting
    from app.models.classes import MasterClass, Enrollment
    from app.models.sales import Order, OrderItem, Payment
    from app.models.enums import (
        UserRole, PaintingStatus, MasterClassStatus,
        EnrollmentStatus, OrderStatus, PaymentStatus,
    )
    from app.security.passwords import hash_password
    from app.config import Config
    import os as _os

    demo_password = _os.environ.get('SEED_DEMO_PASSWORD', 'Demo!2026')

    app = create_app()

    with app.app_context():
        if fresh:
            print('Очистка БД (TRUNCATE)...')
            db.session.execute(db.text(
                'TRUNCATE TABLE payments, order_items, orders, enrollments, '
                'master_classes, paintings, authors, user_sessions, audit_logs, users '
                'RESTART IDENTITY CASCADE'
            ))
            db.session.commit()
            print('[OK] БД очищена')

        # Проверка: не пусто ли уже
        if User.query.count() > 0 and not fresh:
            print('[WARN] В БД уже есть данные. Используйте --fresh для перезаливки.')
            return

        now = datetime.now(timezone.utc)

        # --- 1. Пользователи (~120 + 3 демо) ---
        print('Генерация пользователей...')
        demo_users = []
        for role, username, email in [
            (UserRole.ADMIN.value, 'admin', 'admin@artstudio.ru'),
            (UserRole.EMPLOYEE.value, 'employee', 'employee@artstudio.ru'),
            (UserRole.CLIENT.value, 'client', 'client@artstudio.ru'),
        ]:
            pw_hash = hash_password(demo_password)
            u = User(
                username=username, email=email,
                password_hash=pw_hash, role=role, is_active=True,
                phone_enc=generate_phone(), phone_tail=generate_phone()[-4:],
                document_type='passport',
                document_number_enc=f'{random.randint(1000, 9999)}{random.randint(100000, 999999)}',
            )
            db.session.add(u)
            demo_users.append(u)

        # Обычные пользователи
        batch = []
        used_names = set()
        for i in range(117):
            name = generate_full_name()
            while name in used_names:
                name = generate_full_name()
            used_names.add(name)
            username = f'user{i+1}'
            role = UserRole.EMPLOYEE.value if i < 7 else UserRole.CLIENT.value
            phone = generate_phone()
            doc_num = f'{random.randint(1000, 9999)}{random.randint(100000, 999999)}'
            batch.append(User(
                username=username,
                email=f'{username}@example.com',
                password_hash=hash_password(demo_password),
                role=role, is_active=True,
                phone_enc=phone, phone_tail=phone[-4:],
                document_type=random.choice(DOCUMENT_TYPES),
                document_number_enc=doc_num,
                last_login_at=now - timedelta(days=random.randint(1, 700)),
            ))
        db.session.add_all(batch)
        db.session.commit()
        total_users = User.query.count()
        print(f'  [OK] Пользователей: {total_users}')

        # --- 2. Авторы (~300) ---
        print('Генерация авторов...')
        batch = []
        used_authors = set()
        for i in range(300):
            name = generate_full_name()
            while name in used_authors:
                name = generate_full_name()
            used_authors.add(name)
            batch.append(Author(
                full_name=name,
                bio=f'Художник, работает в технике {random.choice(STYLES)}. '
                    f'Участвует в выставках с {random.randint(2015, 2024)} года.',
                created_by=random.choice(demo_users + batch[:0]).id if batch else demo_users[0].id,
            ))
        db.session.add_all(batch)
        db.session.commit()
        total_authors = Author.query.count()
        print(f'  [OK] Авторов: {total_authors}')

        # --- 3. Картины (5200+) ---
        print('Генерация картин (5200+)...')
        author_ids = [a.id for a in Author.query.all()]
        employee_ids = [u.id for u in User.query.filter_by(role=UserRole.EMPLOYEE.value).all()]

        batch = []
        batch_size = 1000
        generated = 0
        target = 5200

        while generated < target:
            remaining = target - generated
            chunk = min(batch_size, remaining)

            for _ in range(chunk):
                style = random.choice(STYLES)
                technique = random.choice(TECHNIQUES)
                price = Decimal(random.choice(
                    [500, 800, 1000, 1200, 1500, 2000, 2500, 3000, 3500, 4000, 5000,
                     6000, 7000, 8000, 10000, 12000, 15000, 20000, 25000, 50000]
                ))

                # 70% on_sale, 15% sold, 10% archived, 5% draft
                r = random.random()
                if r < 0.70:
                    status = PaintingStatus.ON_SALE.value
                    stock = random.choice([1, 1, 1, 2, 3, 5])
                elif r < 0.85:
                    status = PaintingStatus.SOLD.value
                    stock = 0
                elif r < 0.95:
                    status = PaintingStatus.ARCHIVED.value
                    stock = 0
                else:
                    status = PaintingStatus.DRAFT.value
                    stock = 1

                days_ago = random.randint(0, 730)
                created = now - timedelta(days=days_ago)

                batch.append(Painting(
                    title=f'{random.choice(TITLES)} #{generated + 1}',
                    description=f'Работа в технике {technique}, стиль — {style}. '
                                f'Размер {random.randint(20, 100)}×{random.randint(20, 100)} см. '
                                f'{random.choice(["Уникальная работа", "Авторская копия", "Оригинал"])}',
                    author_id=random.choice(author_ids),
                    style=style,
                    technique=technique,
                    width_cm=random.randint(20, 100),
                    height_cm=random.randint(20, 100),
                    year_created=random.randint(2015, 2026),
                    price=price,
                    stock_quantity=stock,
                    status=status,
                    is_published=status != PaintingStatus.DRAFT.value,
                    published_by=random.choice(employee_ids) if employee_ids else 1,
                    published_at=created,
                    created_at=created,
                ))

            db.session.bulk_save_objects(batch)
            db.session.commit()
            generated += len(batch)
            batch.clear()
            print(f'  ... {generated}/{target}')

        total_paintings = Painting.query.count()
        print(f'  [OK] Картин: {total_paintings}')

        # --- 4. Мастер-классы (~200) ---
        print('Генерация мастер-классов...')
        batch = []
        for i in range(200):
            days_offset = random.randint(-180, 180)
            scheduled = now + timedelta(days=days_offset)
            capacity = random.choice([6, 8, 10, 12, 15, 20])

            if days_offset < -30:
                status = MasterClassStatus.COMPLETED.value
            elif days_offset < 0:
                status = MasterClassStatus.COMPLETED.value
            elif random.random() < 0.05:
                status = MasterClassStatus.CANCELLED.value
            else:
                status = MasterClassStatus.PLANNED.value

            batch.append(MasterClass(
                title=f'{random.choice(CLASS_TITLES)} #{i+1}',
                description=f'Мастер-класс по технике {random.choice(STYLES)}. '
                            f'Подходит для {random.choice(["начинающих", "продолжающих", "любого уровня"])}.',
                instructor=random.choice(INSTRUCTORS),
                scheduled_at=scheduled,
                duration_minutes=random.choice([60, 90, 120, 180]),
                capacity=capacity,
                price=Decimal(random.choice([500, 800, 1000, 1200, 1500, 2000, 3000])),
                status=status,
                room=random.choice(ROOMS),
                created_by=random.choice(employee_ids) if employee_ids else 1,
                created_at=now - timedelta(days=random.randint(1, 365)),
            ))
        db.session.add_all(batch)
        db.session.commit()
        total_mc = MasterClass.query.count()
        print(f'  [OK] Мастер-классов: {total_mc}')

        # --- 5. Записи (~1200) ---
        print('Генерация записей на МК...')
        client_ids = [u.id for u in User.query.filter_by(role=UserRole.CLIENT.value).all()]
        mc_ids = [mc.id for mc in MasterClass.query.all()]

        batch = []
        seen = set()
        for _ in range(1200):
            mc_id = random.choice(mc_ids)
            user_id = random.choice(client_ids)
            if (mc_id, user_id) in seen:
                continue
            seen.add((mc_id, user_id))

            mc = db.session.get(MasterClass, mc_id)
            enrolled_count = sum(1 for e in batch
                                 if e.master_class_id == mc_id
                                 and e.status == EnrollmentStatus.ENROLLED.value)
            r = random.random()
            if mc.status == MasterClassStatus.COMPLETED.value:
                status = EnrollmentStatus.ATTENDED.value if r < 0.7 else EnrollmentStatus.NO_SHOW.value
            elif r < 0.05:
                status = EnrollmentStatus.CANCELLED.value
            elif enrolled_count >= mc.capacity:
                status = EnrollmentStatus.WAITLIST.value
            else:
                status = EnrollmentStatus.ENROLLED.value

            batch.append(Enrollment(
                master_class_id=mc_id,
                user_id=user_id,
                status=status,
                enrolled_at=mc.scheduled_at - timedelta(days=random.randint(1, 30)),
                cancelled_at=(mc.scheduled_at - timedelta(days=random.randint(0, 5)))
                              if status == EnrollmentStatus.CANCELLED.value else None,
            ))
        db.session.bulk_save_objects(batch)
        db.session.commit()
        total_enr = Enrollment.query.count()
        print(f'  [OK] Записей: {total_enr}')

        # --- 6. Заказы (~1500) + позиции + платежи ---
        print('Генерация заказов...')
        on_sale_paintings = Painting.query.filter(
            Painting.status.in_([PaintingStatus.ON_SALE.value, PaintingStatus.SOLD.value])
        ).all()

        batch_orders = []
        batch_items = []
        batch_payments = []
        item_count = 0

        for i in range(1500):
            user_id = random.choice(client_ids)
            num_items = random.choices([1, 2, 3, 4], weights=[50, 30, 15, 5])[0]
            chosen = random.sample(on_sale_paintings, min(num_items, len(on_sale_paintings)))

            total = Decimal('0')
            items_data = []
            for p in chosen:
                qty = 1
                unit = p.price
                line = unit * qty
                total += line
                items_data.append((p, qty, unit, line))

            days_ago = random.randint(0, 730)
            created = now - timedelta(days=days_ago)

            # Статус заказа
            r = random.random()
            if r < 0.65:
                status = OrderStatus.PAID.value
                paid_at = created + timedelta(hours=random.randint(1, 24))
            elif r < 0.80:
                status = OrderStatus.COMPLETED.value
                paid_at = created + timedelta(hours=random.randint(1, 24))
            elif r < 0.90:
                status = OrderStatus.PENDING_PAYMENT.value
                paid_at = None
            elif r < 0.97:
                status = OrderStatus.CANCELLED.value
                paid_at = None
            else:
                status = OrderStatus.REFUNDED.value
                paid_at = created + timedelta(hours=random.randint(1, 24))

            order_number = f'AW-{created.strftime("%Y%m%d")}-{uuid.uuid4().hex[:4].upper()}'

            order = Order(
                order_number=order_number,
                user_id=user_id,
                status=status,
                total_amount=total,
                created_at=created,
                updated_at=created,
                paid_at=paid_at,
                cancelled_at=created if status == OrderStatus.CANCELLED.value else None,
                comment=random.choice(['', '', '', 'Доставка курьером', 'Самовывоз', 'Подарок']),
            )
            db.session.add(order)
            db.session.flush()  # получаем order.id ДО добавления позиций

            for p, qty, unit, line in items_data:
                db.session.add(OrderItem(
                    order_id=order.id,   # явный FK — не зависит от relationship-атрибута
                    painting_id=p.id,
                    quantity=qty,
                    unit_price=unit,
                    line_total=line,
                ))
                item_count += 1

            # Платёж для оплаченных
            if status in (OrderStatus.PAID.value, OrderStatus.COMPLETED.value, OrderStatus.REFUNDED.value):
                card = generate_card_number()
                pay_status = PaymentStatus.REFUNDED.value if status == OrderStatus.REFUNDED.value else PaymentStatus.APPROVED.value
                db.session.add(Payment(
                    order_id=order.id,
                    amount=total,
                    status=pay_status,
                    provider='internal_simulation',
                    card_number_enc=card,
                    card_holder_enc=generate_full_name().upper(),
                    card_exp_month=random.randint(1, 12),
                    card_exp_year=random.randint(2027, 2035),
                    card_last4=card[-4:],
                    transaction_id=str(uuid.uuid4()),
                    created_at=paid_at or created,
                ))

            # Периодический commit (батчами по 200)
            if (i + 1) % 200 == 0:
                db.session.commit()
                print(f'  ... {i+1}/1500 заказов')

        db.session.commit()

        total_orders = Order.query.count()
        total_items = OrderItem.query.count()
        total_payments = Payment.query.count()
        print(f'  [OK] Заказов: {total_orders}, позиций: {total_items}, платежей: {total_payments}')

        # --- Итоги ---
        print()
        print('=' * 50)
        print('  ИТОГИ СИДИНГА')
        print('=' * 50)
        print(f'  users:          {User.query.count()}')
        print(f'  authors:        {Author.query.count()}')
        print(f'  paintings:      {Painting.query.count()}  ← основная таблица')
        print(f'  master_classes: {MasterClass.query.count()}')
        print(f'  enrollments:    {Enrollment.query.count()}')
        print(f'  orders:         {Order.query.count()}')
        print(f'  order_items:    {OrderItem.query.count()}')
        print(f'  payments:       {Payment.query.count()}')
        print('=' * 50)
        print(f'  Демо-учётки (пароль: {demo_password}):')
        print(f'    admin@artstudio.ru    (администратор)')
        print(f'    employee@artstudio.ru (сотрудник)')
        print(f'    client@artstudio.ru   (клиент)')
        print('=' * 50)


if __name__ == '__main__':
    fresh = '--fresh' in sys.argv
    seed(fresh=fresh)
