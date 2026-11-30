"""
Формы каталога: публикация/редактирование картины и фильтр каталога.
"""
from flask_wtf import FlaskForm
from wtforms import (
    StringField, TextAreaField, IntegerField, DecimalField,
    SelectField, SubmitField,
)
from wtforms.validators import (
    DataRequired, Length, NumberRange, Optional,
)
from app.models.enums import PaintingStatus


class PaintingForm(FlaskForm):
    """Создание/редактирование картины (сотрудник/админ)."""
    title = StringField(
        'Название',
        validators=[DataRequired(message='Введите название'),
                    Length(max=300)],
    )
    description = TextAreaField(
        'Описание',
        validators=[Optional(), Length(max=5000)],
    )
    author_id = SelectField(
        'Автор',
        coerce=int,
        validators=[DataRequired(message='Выберите автора')],
    )
    style = StringField(
        'Стиль (масло, акварель, ...)',
        validators=[Optional(), Length(max=50)],
    )
    technique = StringField(
        'Техника',
        validators=[Optional(), Length(max=50)],
    )
    width_cm = IntegerField(
        'Ширина (см)',
        validators=[Optional(), NumberRange(min=1, max=10000)],
    )
    height_cm = IntegerField(
        'Высота (см)',
        validators=[Optional(), NumberRange(min=1, max=10000)],
    )
    year_created = IntegerField(
        'Год создания',
        validators=[Optional(), NumberRange(min=1000, max=2999)],
    )
    price = DecimalField(
        'Цена (₽)',
        validators=[DataRequired(message='Введите цену'),
                    NumberRange(min=0, message='Цена не может быть отрицательной')],
    )
    stock_quantity = IntegerField(
        'Количество (1 — оригинал)',
        validators=[DataRequired(message='Введите количество'),
                    NumberRange(min=0, max=10000)],
    )
    status = SelectField(
        'Статус',
        choices=[(s.value, s.value) for s in PaintingStatus],
        validators=[DataRequired()],
    )
    submit = SubmitField('Сохранить')


class CatalogFilterForm(FlaskForm):
    """Фильтр каталога (GET-параметры)."""
    search = StringField('Поиск', validators=[Optional(), Length(max=200)])
    style = SelectField('Стиль', choices=[], validators=[Optional()])
    sort = SelectField(
        'Сортировка',
        choices=[
            ('new', 'Сначала новые'),
            ('old', 'Сначала старые'),
            ('price_asc', 'Цена: по возрастанию'),
            ('price_desc', 'Цена: по убыванию'),
            ('title', 'По названию'),
        ],
        validators=[Optional()],
    )
