"""
Перечисления (статусы, роли, действия аудита).

Хранятся в БД как VARCHAR + CHECK (не native ENUM PostgreSQL),
что проще менять и удобнее для DataLens.
В коде используются как Enum, чтобы избежать «магических строк».
"""
from enum import Enum


class UserRole(str, Enum):
    """Роли пользователей (этап 1: матрица доступа)."""
    GUEST = 'guest'
    CLIENT = 'client'
    EMPLOYEE = 'employee'
    ADMIN = 'admin'


class PaintingStatus(str, Enum):
    """Статусы картин."""
    DRAFT = 'draft'           # черновик (не опубликована)
    ON_SALE = 'on_sale'       # в продаже
    RESERVED = 'reserved'     # забронирована
    SOLD = 'sold'             # продана
    ARCHIVED = 'archived'     # снята с продажи


class MasterClassStatus(str, Enum):
    """Статусы мастер-классов."""
    PLANNED = 'planned'
    IN_PROGRESS = 'in_progress'
    COMPLETED = 'completed'
    CANCELLED = 'cancelled'


class EnrollmentStatus(str, Enum):
    """Статусы записей на мастер-классы."""
    ENROLLED = 'enrolled'
    WAITLIST = 'waitlist'       # лист ожидания (нет мест)
    CANCELLED = 'cancelled'
    ATTENDED = 'attended'       # посетил
    NO_SHOW = 'no_show'         # не пришёл


class OrderStatus(str, Enum):
    """Статусы заказов."""
    PENDING_PAYMENT = 'pending_payment'  # ожидает оплаты
    PAID = 'paid'                         # оплачен
    PROCESSING = 'processing'             # в обработке
    COMPLETED = 'completed'               # завершён
    CANCELLED = 'cancelled'               # отменён
    REFUNDED = 'refunded'                 # возврат


class PaymentStatus(str, Enum):
    """Статусы платежей (имитация)."""
    INITIATED = 'initiated'
    APPROVED = 'approved'
    DECLINED = 'declined'
    REFUNDED = 'refunded'


class AuditAction(str, Enum):
    """Действия для журнала аудита (этап 3)."""
    LOGIN_OK = 'LOGIN_OK'
    LOGIN_FAIL = 'LOGIN_FAIL'
    LOGOUT = 'LOGOUT'
    ACCOUNT_LOCKED = 'ACCOUNT_LOCKED'
    RATE_LIMITED = 'RATE_LIMITED'
    ACCESS_DENIED = 'ACCESS_DENIED'
    CSRF_BLOCK = 'CSRF_BLOCK'
    PASSWORD_CHANGED = 'PASSWORD_CHANGED'
    DECRYPT_PII = 'DECRYPT_PII'
    ORDER_PAID = 'ORDER_PAID'
    PAYMENT_DECLINED = 'PAYMENT_DECLINED'
    ROLE_CHANGED = 'ROLE_CHANGED'
    USER_BLOCKED = 'USER_BLOCKED'
    SESSION_REVOKED = 'SESSION_REVOKED'
    PAINTING_CREATE = 'PAINTING_CREATE'
    PAINTING_UPDATE = 'PAINTING_UPDATE'
    PAINTING_ARCHIVE = 'PAINTING_ARCHIVE'
    ENROLLMENT_CREATE = 'ENROLLMENT_CREATE'
    ENROLLMENT_CANCEL = 'ENROLLMENT_CANCEL'


class Severity(str, Enum):
    """Уровни серьёзности событий аудита."""
    INFO = 'INFO'
    WARN = 'WARN'
    ERROR = 'ERROR'
