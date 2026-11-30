"""
Формы аутентификации: регистрация и вход.

Flask-WTF FlaskForm — декларативное описание полей с валидаторами.
CSRF-токен добавляется автоматически (через макрос в шаблонах).
"""
from flask_wtf import FlaskForm
from wtforms import (
    StringField, PasswordField, SubmitField,
)
from wtforms.validators import (
    DataRequired, Length, Email, EqualTo, Optional, Regexp,
)


class RegisterForm(FlaskForm):
    """Регистрация нового клиента."""
    username = StringField(
        'Имя пользователя',
        validators=[DataRequired(message='Введите имя пользователя'),
                    Length(min=3, max=64, message='От 3 до 64 символов')],
    )
    email = StringField(
        'Email',
        validators=[DataRequired(message='Введите email'),
                    Email(message='Некорректный email'),
                    Length(max=255)],
    )
    phone = StringField(
        'Телефон (+7...)',
        validators=[
            Optional(),
            Length(max=20, message='Слишком длинный номер'),
            Regexp(r'^\+?[\d\s\-\(\)]+$',
                   message='Телефон может содержать только цифры, пробелы, дефисы и скобки'),
        ],
    )
    password = PasswordField(
        'Пароль',
        validators=[DataRequired(message='Введите пароль'),
                    Length(min=8, max=72, message='От 8 до 72 символов')],
    )
    password2 = PasswordField(
        'Повторите пароль',
        validators=[DataRequired(message='Повторите пароль'),
                    EqualTo('password', message='Пароли не совпадают')],
    )
    submit = SubmitField('Зарегистрироваться')


class LoginForm(FlaskForm):
    """Вход в систему."""
    email = StringField(
        'Email',
        validators=[DataRequired(message='Введите email')],
    )
    password = PasswordField(
        'Пароль',
        validators=[DataRequired(message='Введите пароль')],
    )
    submit = SubmitField('Войти')
