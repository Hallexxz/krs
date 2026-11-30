# Пакет forms — WTF-формы с валидаторами и CSRF-токеном.
from app.forms.auth import RegisterForm, LoginForm
from app.forms.catalog import PaintingForm, CatalogFilterForm
from app.forms.classes import MasterClassForm, EnrollForm
from app.forms.shop import AddToCartForm, CartItemForm, CheckoutForm, PaymentForm
from app.forms.profile import ProfileForm, PasswordChangeForm

__all__ = [
    'RegisterForm', 'LoginForm',
    'PaintingForm', 'CatalogFilterForm',
    'MasterClassForm', 'EnrollForm',
    'AddToCartForm', 'CartItemForm', 'CheckoutForm', 'PaymentForm',
    'ProfileForm', 'PasswordChangeForm',
]
