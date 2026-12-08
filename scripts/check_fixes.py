#!/usr/bin/env python
"""Проверка трёх правок: фамилии, 403-сообщение, телефон."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

print("1. Склонение женских фамилий")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'scripts'))
from seed_db import decline_female_surname
cases = [("Иванов","Иванова"), ("Попов","Попова"), ("Лебедев","Лебедева"),
         ("Никитин","Никитина"), ("Соколов","Соколова"), ("Морозов","Морозова")]
for male, expected in cases:
    got = decline_female_surname(male)
    print(f"   {'OK' if got==expected else 'FAIL'}  {male} -> {got} (ожидалось {expected})")

print()
print("2. Валидация телефона (буквы отклоняются)")
from app import create_app, TestConfig
from werkzeug.datastructures import MultiDict
app = create_app(TestConfig)
with app.test_request_context('/', method='POST'):
    from app.forms.auth import RegisterForm
    # Телефон с буквами — должна быть ошибка
    f_bad = RegisterForm(formdata=MultiDict([
        ('username','testuser'), ('email','test@example.com'),
        ('phone','abcXYZ'), ('password','SecurePass2026'),
        ('password2','SecurePass2026'), ('submit','x'),
    ]))
    f_bad.validate()
    if f_bad.phone.errors:
        print(f"   OK  Буквы отклонены: {f_bad.phone.errors[0]}")
    else:
        print("   FAIL  Буквы прошли валидацию!")

    # Корректный телефон — ошибок нет
    f_ok = RegisterForm(formdata=MultiDict([
        ('username','testuser2'), ('email','test2@example.com'),
        ('phone','+7 999 123-45-67'), ('password','SecurePass2026'),
        ('password2','SecurePass2026'), ('submit','x'),
    ]))
    f_ok.validate()
    if not f_ok.phone.errors:
        print("   OK  Корректный телефон принят")
    else:
        print(f"   FAIL  Корректный телефон отклонён: {f_ok.phone.errors}")

print()
print("3. Сообщение 403 для сотрудника, обращающегося к админ-маршруту")
from app.extensions import db
with app.app_context():
    db.drop_all()
    db.create_all()
    from app.models.user import User
    from app.security.passwords import hash_password
    from app.models.enums import UserRole
    emp = User(username='worker', email='w@e.com',
               password_hash=hash_password('Worker2026'), role=UserRole.EMPLOYEE.value)
    adm = User(username='boss', email='b@e.com',
               password_hash=hash_password('Boss2026'), role=UserRole.ADMIN.value)
    db.session.add_all([emp, adm])
    db.session.commit()

with app.test_client() as c:
    # Вход как сотрудник
    c.post('/auth/login', data=MultiDict([
        ('email','w@e.com'), ('password','Worker2026'), ('submit','x'),
    ]))
    # Обращение к админ-маршруту
    r = c.get('/staff/security/logs')
    body = r.data.decode('utf-8')
    if 'администратора' in body:
        print(f"   OK  403 содержит 'администратора' (статус {r.status_code})")
    else:
        print(f"   FAIL  403 не содержит причину (статус {r.status_code})")
        print(f"   фрагмент: {body[body.find('error-detail'):body.find('error-detail')+200]}")
