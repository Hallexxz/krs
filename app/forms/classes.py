"""
Формы мастер-классов: создание/редактирование и запись.
"""
from flask_wtf import FlaskForm
from wtforms import (
    StringField, TextAreaField, IntegerField, DateTimeField,
    DecimalField, SubmitField,
)
from wtforms.validators import (
    DataRequired, Length, NumberRange, Optional,
)


class MasterClassForm(FlaskForm):
    """Создание/редактирование мастер-класса (сотрудник/админ)."""
    title = StringField(
        'Название',
        validators=[DataRequired(message='Введите название'),
                    Length(max=300)],
    )
    description = TextAreaField(
        'Описание',
        validators=[Optional(), Length(max=5000)],
    )
    instructor = StringField(
        'Преподаватель',
        validators=[Optional(), Length(max=200)],
    )
    scheduled_at = DateTimeField(
        'Дата и время проведения',
        format='%Y-%m-%dT%H:%M',
        validators=[DataRequired(message='Укажите дату и время')],
    )
    duration_minutes = IntegerField(
        'Длительность (мин)',
        validators=[DataRequired(message='Введите длительность'),
                    NumberRange(min=15, max=600)],
    )
    capacity = IntegerField(
        'Вместимость',
        validators=[DataRequired(message='Введите вместимость'),
                    NumberRange(min=1, max=100)],
    )
    price = DecimalField(
        'Цена (₽)',
        validators=[DataRequired(message='Введите цену'),
                    NumberRange(min=0)],
    )
    room = StringField(
        'Аудитория',
        validators=[Optional(), Length(max=100)],
    )
    submit = SubmitField('Сохранить')


class EnrollForm(FlaskForm):
    """Запись на мастер-класс (клиент)."""
    submit = SubmitField('Записаться')
