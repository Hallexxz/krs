"""
Формы магазина: корзина, оформление заказа, оплата.
"""
from flask_wtf import FlaskForm
from wtforms import (
    IntegerField, StringField, SubmitField, HiddenField,
)
from wtforms.validators import (
    DataRequired, Length, NumberRange, Optional,
)


class AddToCartForm(FlaskForm):
    """Добавить картину в корзину."""
    painting_id = HiddenField(validators=[DataRequired()])
    quantity = IntegerField(
        'Количество',
        default=1,
        validators=[NumberRange(min=1, max=99)],
    )
    submit = SubmitField('В корзину')


class CartItemForm(FlaskForm):
    """Изменить количество в корзине."""
    quantity = IntegerField(
        'Количество',
        validators=[NumberRange(min=1, max=99)],
    )
    submit = SubmitField('Обновить')


class CheckoutForm(FlaskForm):
    """Оформление заказа."""
    comment = StringField(
        'Комментарий к заказу',
        validators=[Optional(), Length(max=500)],
    )
    submit = SubmitField('Оформить заказ')


class PaymentForm(FlaskForm):
    """Оплата заказа (имитация). Реквизиты шифруются перед сохранением."""
    card_number = StringField(
        'Номер карты',
        validators=[DataRequired(message='Введите номер карты'),
                    Length(min=13, max=19, message='13–19 цифр')],
    )
    card_holder = StringField(
        'Имя держателя',
        validators=[DataRequired(message='Введите имя держателя'),
                    Length(max=100)],
    )
    card_exp_month = IntegerField(
        'Месяц истечения',
        validators=[DataRequired(), NumberRange(min=1, max=12)],
    )
    card_exp_year = IntegerField(
        'Год истечения',
        validators=[DataRequired(), NumberRange(min=2026, max=2099)],
    )
    submit = SubmitField('Оплатить')
