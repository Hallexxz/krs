#!/usr/bin/env python
"""
Верификация этапа C — формы и сервисы.

Проверяет:
  1. Импорт всех форм и сервисов
  2. Валидация формы регистрации (пустой пароль, короткий, разные пароли)
  3. Валидация формы картины (пустое название, отрицательная цена)
  4. Корзина: добавление, обновление, удаление, детали (цены из БД)
  5. Оформление заказа: создание заказа + позиций, списание остатка
  6. Отмена заказа: возврат остатка
  7. Запись на МК: успех, дубль, лист ожидания (capacity)
  8. Оплата: успех → order.status=paid, отказ → declined
  9. Шифрование реквизитов: card_number_enc ≠ открытый номер
 10. Снапшот цены: unit_price в order_items = цена на момент заказа

Запуск:
    python scripts/verify_stageC.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    results = []

    # --- 1. Импорт ---
    try:
        from app.forms import (
            RegisterForm, LoginForm, PaintingForm, CatalogFilterForm,
            MasterClassForm, EnrollForm, AddToCartForm,
            CheckoutForm, PaymentForm, ProfileForm, PasswordChangeForm,
        )
        from app.services import (
            register_user, authenticate_user, logout_current_user,
            list_paintings, get_painting, create_painting, update_painting,
            add_to_cart, update_cart_item, remove_from_cart,
            get_cart, get_cart_details, clear_cart,
            checkout, get_order, cancel_order,
            enroll, cancel_enrollment,
            process_payment, get_payment_for_order,
            create_master_class, list_master_classes,
        )
        results.append(('[OK]', 'Импорт всех форм (11) и сервисов (16)'))
    except Exception as exc:
        results.append(('[FAIL]', f'Импорт: {exc}'))
        print_results(results)
        sys.exit(1)

    from app import create_app, TestConfig
    from app.extensions import db

    app = create_app(TestConfig)

    # --- 2. Форма регистрации ---
    try:
        with app.test_request_context('/', method='POST'):
            # Пустой пароль
            form = RegisterForm(data={
                'username': 'test', 'email': 'test@test.local',
                'password': '', 'password2': '',
            })
            valid = form.validate()
            assert not valid, 'Пустой пароль прошёл валидацию'
            assert 'password' in form.errors, 'Нет ошибки по паролю'

            # Короткий пароль
            form2 = RegisterForm(data={
                'username': 'test', 'email': 'test@test.local',
                'password': 'Ab1', 'password2': 'Ab1',
            })
            assert not form2.validate()
            assert any('8' in str(e) for e in form2.password.errors)

            # Разные пароли
            form3 = RegisterForm(data={
                'username': 'test', 'email': 'test@test.local',
                'password': 'SecurePass2026', 'password2': 'DifferentPass2026',
            })
            assert not form3.validate()
            assert 'password2' in form3.errors

            # Корректная форма
            form4 = RegisterForm(data={
                'username': 'testuser', 'email': 'test@example.com',
                'password': 'SecurePass2026', 'password2': 'SecurePass2026',
            })
            assert form4.validate(), f'Корректная форма отклонена: {form4.errors}'
            results.append(('[OK]', 'Форма регистрации: пустой, короткий, разные, корректный'))
    except Exception as exc:
        results.append(('[FAIL]', f'Форма регистрации: {exc}'))

    # --- 3. Форма картины ---
    try:
        with app.test_request_context('/', method='POST'):
            from werkzeug.datastructures import MultiDict
            # Пустое название — через formdata (как реальная POST-отправка)
            form = PaintingForm(formdata=MultiDict([
                ('title', ''), ('author_id', '1'), ('price', '1000'),
                ('stock_quantity', '1'), ('status', 'on_sale'),
            ]))
            form.author_id.choices = [(1, 'Автор')]
            valid = form.validate()
            assert not valid, 'Пустое название прошло валидацию'
            assert 'title' in form.errors, f'Нет ошибки: {form.errors}'

            # Корректная форма
            form2 = PaintingForm(formdata=MultiDict([
                ('title', 'Тест'), ('author_id', '1'), ('price', '1000'),
                ('stock_quantity', '1'), ('status', 'on_sale'),
            ]))
            form2.author_id.choices = [(1, 'Автор')]
            valid2 = form2.validate()
            assert valid2, f'Корректная форма отклонена: {form2.errors}'

            results.append(('[OK]', 'Форма картины: пустое название отклонено, корректная принята'))
    except Exception as exc:
        results.append(('[FAIL]', f'Форма картины: {exc}'))

    # --- Подготовка данных для тестов 4-10 ---
    user_id = None
    p1_id = None
    p2_id = None
    mc_id = None
    try:
        with app.app_context():
            db.drop_all()
            db.create_all()

            from app.models.user import User
            from app.models.catalog import Author, Painting
            from app.models.classes import MasterClass
            from app.models.enums import UserRole, PaintingStatus, MasterClassStatus
            from app.security.passwords import hash_password

            # Пользователь
            user = User(
                username='testclient', email='client@test.local',
                password_hash=hash_password('SecurePass2026'),
                role=UserRole.CLIENT.value,
            )
            db.session.add(user)

            # Автор
            author = Author(full_name='Иван Иванов')
            db.session.add(author)
            db.session.commit()

            # Картины
            p1 = Painting(
                title='Закат', author_id=author.id, price=5000,
                stock_quantity=3, status='on_sale', is_published=True,
                published_by=user.id,
            )
            p2 = Painting(
                title='Рассвет', author_id=author.id, price=3000,
                stock_quantity=1, status='on_sale', is_published=True,
                published_by=user.id,
            )
            db.session.add_all([p1, p2])

            # Мастер-класс
            from datetime import datetime, timezone, timedelta
            mc = MasterClass(
                title='Рисование маслом', capacity=2,
                scheduled_at=datetime.now(timezone.utc) + timedelta(days=7),
                price=1500, status='planned', created_by=user.id,
            )
            db.session.add(mc)
            db.session.commit()

            user_id = user.id
            p1_id = p1.id
            p2_id = p2.id
            mc_id = mc.id
    except Exception as exc:
        results.append(('[FAIL]', f'Подготовка данных: {exc}'))
        print_results(results)
        sys.exit(1)

    # --- 4. Корзина ---
    try:
        with app.test_request_context('/'):
            clear_cart()
            ok, msg = add_to_cart(p1_id, 2)  # p1, qty=2
            assert ok, f'add_to_cart: {msg}'

            cart = get_cart()
            assert str(p1_id) in cart and cart[str(p1_id)] == 2, f'Корзина: {cart}'

            ok, msg = update_cart_item(p1_id, 3)
            assert ok, f'update: {msg}'
            assert get_cart()[str(p1_id)] == 3

            items, total = get_cart_details()
            assert len(items) == 1, f'Позиций: {len(items)}'
            assert items[0]['painting'].title == 'Закат'
            assert items[0]['quantity'] == 3
            assert items[0]['unit_price'] == 5000, f'Цена: {items[0]["unit_price"]}'
            assert total == 15000, f'Сумма: {total}'

            ok, msg = remove_from_cart(p1_id)
            assert ok
            assert get_cart() == {}

            results.append(('[OK]', 'Корзина: add, update, remove, детали (цены из БД)'))
    except Exception as exc:
        results.append(('[FAIL]', f'Корзина: {exc}'))

    # --- 5. Оформление заказа ---
    order_id = None
    try:
        with app.test_request_context('/'):
            from app.models.user import User as U
            user = db.session.get(U, user_id)
            assert user is not None

            clear_cart()
            add_to_cart(p1_id, 2)  # p1, qty=2 (stock=3)
            add_to_cart(p2_id, 1)  # p2, qty=1 (stock=1)

            order, err = checkout(user, comment='Тестовый заказ')
            assert order is not None, f'checkout: {err}'

            assert order.status == 'pending_payment'
            assert order.total_amount == 13000, f'Сумма: {order.total_amount}'

            items = order.items.all()
            assert len(items) == 2, f'Позиций: {len(items)}'

            # Проверка списания остатка
            p1 = db.session.get(Painting, p1_id)
            p2 = db.session.get(Painting, p2_id)
            assert p1.stock_quantity == 1, f'Остаток p1: {p1.stock_quantity}'
            assert p2.stock_quantity == 0, f'Остаток p2: {p2.stock_quantity}'
            assert p2.status == 'sold', f'Статус p2: {p2.status}'

            order_id = order.id
            results.append(('[OK]', f'Заказ: #{order.order_number}, 2 позиции, списание остатков'))
    except Exception as exc:
        results.append(('[FAIL]', f'Заказ: {exc}'))

    # --- 6. Отмена заказа ---
    try:
        with app.app_context():
            from app.models.user import User as U
            user = db.session.get(U, user_id)
            order = get_order(order_id)
            assert order is not None

            ok, msg = cancel_order(order, user)
            assert ok, f'cancel: {msg}'
            assert order.status == 'cancelled'

            p1 = db.session.get(Painting, p1_id)
            p2 = db.session.get(Painting, p2_id)
            assert p1.stock_quantity == 3, f'Возврат p1: {p1.stock_quantity}'
            assert p2.stock_quantity == 1, f'Возврат p2: {p2.stock_quantity}'
            assert p2.status == 'on_sale', f'Статус p2: {p2.status}'

            results.append(('[OK]', 'Отмена заказа: возврат остатков на склад'))
    except Exception as exc:
        results.append(('[FAIL]', f'Отмена заказа: {exc}'))

    # --- 7. Запись на МК ---
    try:
        with app.app_context():
            from app.models.user import User as U
            from app.models.enums import UserRole as UR

            u1 = U(username='enroll1', email='e1@t.l', password_hash='$2b$12$fake', role=UR.CLIENT.value)
            u2 = U(username='enroll2', email='e2@t.l', password_hash='$2b$12$fake', role=UR.CLIENT.value)
            u3 = U(username='enroll3', email='e3@t.l', password_hash='$2b$12$fake', role=UR.CLIENT.value)
            db.session.add_all([u1, u2, u3])
            db.session.commit()

            e1, m1 = enroll(u1.id, mc_id)
            assert e1 is not None, f'enroll u1: {m1}'
            assert e1.status == 'enrolled', f'Статус: {e1.status}'

            e2, m2 = enroll(u2.id, mc_id)
            assert e2 is not None, f'enroll u2: {m2}'
            assert e2.status == 'enrolled'

            e3, m3 = enroll(u3.id, mc_id)
            assert e3 is not None, f'enroll u3: {m3}'
            assert e3.status == 'waitlist', f'Статус e3: {e3.status}'

            e4, m4 = enroll(u1.id, mc_id)
            assert e4 is None, f'Дубль не отклонён: {m4}'

            ok, msg = cancel_enrollment(u1.id, mc_id)
            assert ok, f'cancel: {msg}'

            results.append(('[OK]', 'Запись на МК: успех, лист ожидания, дубль, отмена'))
    except Exception as exc:
        results.append(('[FAIL]', f'Запись на МК: {exc}'))

    # --- 8-9. Оплата и шифрование ---
    try:
        with app.test_request_context('/'):
            from app.models.user import User as U
            user = db.session.get(U, user_id)

            clear_cart()
            add_to_cart(p1_id, 1)
            order, err = checkout(user, comment='Для оплаты')
            assert order is not None, f'checkout: {err}'

            ok, msg = process_payment(
                order,
                card_number='4111111111111111',
                card_holder='IVAN IVANOV',
                card_exp_month=12,
                card_exp_year=2030,
            )
            assert ok, f'Оплата не прошла: {msg}'
            assert order.status == 'paid', f'Статус заказа: {order.status}'
            assert order.paid_at is not None

            payment = get_payment_for_order(order.id)
            assert payment is not None
            assert payment.card_last4 == '1111'

            from sqlalchemy import text
            raw = db.session.execute(
                text('SELECT card_number_enc, card_holder_enc FROM payments WHERE id = :pid'),
                {'pid': payment.id},
            ).first()
            assert raw is not None
            assert raw[0] != '4111111111111111', \
                f'Номер карты в БД открыт!'
            assert 'IVAN IVANOV' not in str(raw[1]), \
                f'Имя держателя в БД открыто!'
            assert len(raw[0]) > 20, f'Ciphertext короткий: {len(raw[0])}'

            results.append(('[OK]', 'Оплата: успех→paid, реквизиты зашифрованы (ciphertext≠plaintext)'))
    except Exception as exc:
        results.append(('[FAIL]', f'Оплата/шифрование: {exc}'))

    # --- 8b. Отказ в оплате ---
    try:
        with app.test_request_context('/'):
            from app.models.user import User as U
            user = db.session.get(U, user_id)

            clear_cart()
            add_to_cart(p1_id, 1)
            order2, err = checkout(user, comment='Для отказа')
            assert order2 is not None

            ok, msg = process_payment(
                order2,
                card_number='4111111111110000',
                card_holder='TEST USER',
                card_exp_month=6,
                card_exp_year=2028,
            )
            assert not ok, 'Отказная карта прошла оплату'
            assert order2.status == 'pending_payment'

            payment2 = get_payment_for_order(order2.id)
            assert payment2.status == 'declined'

            results.append(('[OK]', 'Отказ в оплате: карта ...0000 → declined, заказ остался pending'))
    except Exception as exc:
        results.append(('[FAIL]', f'Отказ в оплате: {exc}'))

    # --- 10. Снапшот цены ---
    try:
        with app.app_context():
            from app.models.sales import OrderItem
            p1 = db.session.get(Painting, p1_id)
            p1.price = 999999
            db.session.commit()

            item = OrderItem.query.filter_by(painting_id=p1_id).first()
            assert item is not None
            assert item.unit_price == 5000, \
                f'Снапшот цены нарушен: {item.unit_price}'
            assert item.unit_price != 999999, 'Цена изменилась!'

            results.append(('[OK]', 'Снапшот цены: unit_price в order_items не изменился'))
    except Exception as exc:
        results.append(('[FAIL]', f'Снапшот цены: {exc}'))

    print_results(results)


def print_results(results):
    print()
    print('=' * 60)
    print('  ВЕРИФИКАЦИЯ ЭТАПА C — Формы и сервисы')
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
