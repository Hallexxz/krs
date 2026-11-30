"""
Сервис мастер-классов: список, детали, CRUD, отметка посещения.
"""
from datetime import datetime, timezone
from decimal import Decimal
from app.extensions import db
from app.models.classes import MasterClass, Enrollment
from app.models.enums import MasterClassStatus, EnrollmentStatus
from app.security.audit import log_event
from app.models.enums import AuditAction


def list_master_classes(page=1, per_page=10, upcoming_only=True):
    """Список мастер-классов с пагинацией."""
    query = MasterClass.query
    if upcoming_only:
        query = query.filter(
            MasterClass.scheduled_at >= datetime.now(timezone.utc),
            MasterClass.status == MasterClassStatus.PLANNED.value,
        )
    query = query.order_by(MasterClass.scheduled_at.asc())
    return query.paginate(page=page, per_page=per_page, error_out=False)


def get_master_class(mc_id):
    """Получить мастер-класс по ID."""
    return db.session.get(MasterClass, mc_id)


def get_enrolled_count(mc_id):
    """Колько записано (статус enrolled)."""
    return Enrollment.query.filter_by(
        master_class_id=mc_id,
        status=EnrollmentStatus.ENROLLED.value,
    ).count()


def create_master_class(form_data, created_by_user):
    """Создать мастер-класс (сотрудник/админ)."""
    mc = MasterClass(
        title=form_data['title'],
        description=form_data.get('description'),
        instructor=form_data.get('instructor'),
        scheduled_at=form_data['scheduled_at'],
        duration_minutes=form_data.get('duration_minutes', 90),
        capacity=form_data['capacity'],
        price=Decimal(str(form_data['price'])),
        room=form_data.get('room'),
        status=MasterClassStatus.PLANNED.value,
        created_by=created_by_user.id,
    )
    db.session.add(mc)
    db.session.commit()
    return mc


def update_master_class(mc, form_data):
    """Обновить мастер-класс."""
    mc.title = form_data['title']
    mc.description = form_data.get('description')
    mc.instructor = form_data.get('instructor')
    mc.scheduled_at = form_data['scheduled_at']
    mc.duration_minutes = form_data.get('duration_minutes', 90)
    mc.capacity = form_data['capacity']
    mc.price = Decimal(str(form_data['price']))
    mc.room = form_data.get('room')
    db.session.commit()
    return mc


def mark_attendance(mc_id, user_id, attended=True):
    """Отметить посещение."""
    enrollment = Enrollment.query.filter_by(
        master_class_id=mc_id, user_id=user_id,
    ).first()
    if enrollment:
        enrollment.status = (
            EnrollmentStatus.ATTENDED.value if attended
            else EnrollmentStatus.NO_SHOW.value
        )
        db.session.commit()
    return enrollment


def get_enrollments_for_class(mc_id):
    """Список записанных на мастер-класс (для сотрудника)."""
    return Enrollment.query.filter_by(
        master_class_id=mc_id,
    ).order_by(Enrollment.enrolled_at).all()
