"""
Реэкспорт всех моделей.

Импорт этого пакета регистрирует все модели в метаданных SQLAlchemy,
что необходимо для db.create_all() и configure_mappers().
"""
from app.models.user import User
from app.models.session import UserSession
from app.models.audit import AuditLog
from app.models.catalog import Author, Painting
from app.models.classes import MasterClass, Enrollment
from app.models.sales import Order, OrderItem, Payment

__all__ = [
    'User', 'UserSession', 'AuditLog',
    'Author', 'Painting',
    'MasterClass', 'Enrollment',
    'Order', 'OrderItem', 'Payment',
]
