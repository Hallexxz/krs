"""
Формы личного кабинета: профиль и смена пароля.
"""
from flask_wtf import FlaskForm
from wtforms import (
    StringField, PasswordField, SelectField, SubmitField,
)
from wtforms.validators import (
    DataRequired, Length, Optional, Regexp,
)


class ProfileForm(FlaskForm):
    """Редактирование профиля (телефон и документ шифруются)."""
    phone = StringField(
        'Телефон (+7...)',
        validators=[
            Optional(),
            Length(max=20),
            Regexp(r'^\+?[\d\s\-\(\)]+$',
                   message='Телефон может содержать только цифры, пробелы, дефисы и скобки'),
        ],
    )
    document_type = SelectField(
        'Тип документа',
        choices=[('', '— не выбран —'),
                 ('passport', 'Паспорт'),
                 ('inn', 'ИНН'),
                 ('snils', 'СНИЛС')],
        validators=[Optional()],
    )
    document_number = StringField(
        'Номер документа',
        validators=[Optional(), Length(max=50)],
    )
    submit = SubmitField('Сохранить')


class PasswordChangeForm(FlaskForm):
    """Смена пароля (требует текущий пароль)."""
    current_password = PasswordField(
        'Текущий пароль',
        validators=[DataRequired(message='Введите текущий пароль')],
    )
    new_password = PasswordField(
        'Новый пароль',
        validators=[DataRequired(message='Введите новый пароль'),
                    Length(min=8, max=72, message='От 8 до 72 символов')],
    )
    new_password2 = PasswordField(
        'Повторите новый пароль',
        validators=[DataRequired(message='Повторите новый пароль')],
    )
    submit = SubmitField('Изменить пароль')
