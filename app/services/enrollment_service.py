"""
Сервис записи на мастер-классы.

Атомарная транзакция с SELECT … FOR UPDATE по master_classes
для защиты от «гонки» при записи (двое одновременно занимают
последнее место).
"""
from datetime import datetime, timezone
from app.extensions import db
from app.models.classes import MasterClass, Enrollment
from app.models.enums import EnrollmentStatus, MasterClassStatus
from app.security.audit import log_event
from app.models.enums import AuditAction


def enroll(user_id, master_class_id):
    """
    Записать пользователя на мастер-класс.

    Возвращает (Enrollment, None) при успехе
    или (None, сообщение_об_ошибке).
    """
    try:
        # Блокировка строки мастер-класса
        mc = (
            db.session.query(MasterClass)
            .filter(MasterClass.id == master_class_id)
            .with_for_update()
            .first()
        )

        if mc is None:
            return None, 'Мастер-класс не найден'

        if mc.status == MasterClassStatus.CANCELLED.value:
            return None, 'Мастер-класс отменён'

        if mc.status == MasterClassStatus.COMPLETED.value:
            return None, 'Мастер-класс уже прошёл'

        # Проверка: не записан ли уже
        existing = Enrollment.query.filter_by(
            master_class_id=master_class_id,
            user_id=user_id,
        ).first()

        if existing:
            if existing.status == EnrollmentStatus.CANCELLED.value:
                # Перезапись
                existing.status = EnrollmentStatus.ENROLLED.value
                existing.cancelled_at = None
                db.session.commit()
                log_event(
                    AuditAction.ENROLLMENT_CREATE,
                    entity_type='enrollment', entity_id=existing.id,
                    user_id=user_id,
                    details={'master_class_id': master_class_id, 're_enroll': True},
                )
                return existing, None
            return None, 'Вы уже записаны на этот мастер-класс'

        # Подсчёт записанных (после блокировки — актуальные данные)
        enrolled_count = Enrollment.query.filter_by(
            master_class_id=master_class_id,
            status=EnrollmentStatus.ENROLLED.value,
        ).count()

        if enrolled_count >= mc.capacity:
            # Мест нет — лист ожидания
            enrollment = Enrollment(
                master_class_id=master_class_id,
                user_id=user_id,
                status=EnrollmentStatus.WAITLIST.value,
            )
            db.session.add(enrollment)
            db.session.commit()
            return enrollment, 'Мест нет. Вы добавлены в лист ожидания.'

        # Создание записи
        enrollment = Enrollment(
            master_class_id=master_class_id,
            user_id=user_id,
            status=EnrollmentStatus.ENROLLED.value,
        )
        db.session.add(enrollment)
        db.session.commit()

        log_event(
            AuditAction.ENROLLMENT_CREATE,
            entity_type='enrollment', entity_id=enrollment.id,
            user_id=user_id,
            details={'master_class_id': master_class_id},
        )

        return enrollment, None

    except Exception as exc:
        db.session.rollback()
        return None, f'Ошибка при записи: {exc}'


def cancel_enrollment(user_id, master_class_id):
    """Отмена записи пользователя на мастер-класс."""
    try:
        enrollment = Enrollment.query.filter_by(
            master_class_id=master_class_id,
            user_id=user_id,
        ).first()

        if not enrollment:
            return False, 'Запись не найдена'

        if enrollment.status == EnrollmentStatus.CANCELLED.value:
            return False, 'Запись уже отменена'

        enrollment.status = EnrollmentStatus.CANCELLED.value
        enrollment.cancelled_at = datetime.now(timezone.utc)
        db.session.commit()

        log_event(
            AuditAction.ENROLLMENT_CANCEL,
            entity_type='enrollment', entity_id=enrollment.id,
            user_id=user_id,
            details={'master_class_id': master_class_id},
        )

        return True, 'Запись отменена'

    except Exception as exc:
        db.session.rollback()
        return False, f'Ошибка: {exc}'


def get_user_enrollments(user_id):
    """Записи пользователя на мастер-классы."""
    return (
        Enrollment.query
        .filter_by(user_id=user_id)
        .order_by(Enrollment.enrolled_at.desc())
        .all()
    )
