"""
Маршруты сотрудника/администратора: CRUD картин и мастер-классов,
записи на МК, журнал аудита, управление пользователями, отзыв сессий.

Защита (этап F):
  - @staff_required на CRUD картин и МК (employee + admin)
  - @admin_required на журнал аудита, управление пользователями, сессии
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import current_user, login_required
from app.forms.catalog import PaintingForm
from app.forms.classes import MasterClassForm
from app.services.catalog_service import (
    list_paintings, get_painting, create_painting, update_painting,
    archive_painting, list_authors,
)
from app.services.classes_service import (
    list_master_classes, get_master_class, create_master_class,
    update_master_class, get_enrollments_for_class, mark_attendance,
)
from app.services.cart_service import get_cart_count
from app.security.rbac import staff_required, admin_required
from app.security.audit import log_event
from app.models.enums import AuditAction, Severity, UserRole
from app.extensions import db

bp = Blueprint('staff', __name__, url_prefix='/staff')


# ============================================================
# CRUD картин (сотрудник + админ)
# ============================================================

@bp.route('/paintings')
@staff_required
def paintings_list():
    """Список картин."""
    page = request.args.get('page', 1, type=int)
    paintings = list_paintings(page=page, per_page=20)
    return render_template('staff/paintings.html', paintings=paintings, cart_count=get_cart_count())


@bp.route('/paintings/new', methods=['GET', 'POST'])
@staff_required
def painting_new():
    """Создание картины."""
    form = PaintingForm()
    form.author_id.choices = [(a.id, a.full_name) for a in list_authors()]
    if form.validate_on_submit():
        painting = create_painting(form.data, current_user)
        flash(f'Картина «{painting.title}» опубликована.', 'success')
        return redirect(url_for('staff.paintings_list'))
    return render_template('staff/painting_form.html', form=form, is_new=True, cart_count=get_cart_count())


@bp.route('/paintings/<int:painting_id>/edit', methods=['GET', 'POST'])
@staff_required
def painting_edit(painting_id):
    """Редактирование картины."""
    painting = get_painting(painting_id)
    if not painting:
        flash('Картина не найдена.', 'danger')
        return redirect(url_for('staff.paintings_list'))

    form = PaintingForm()
    form.author_id.choices = [(a.id, a.full_name) for a in list_authors()]
    if form.validate_on_submit():
        update_painting(painting, form.data, current_user)
        flash('Картина обновлена.', 'success')
        return redirect(url_for('staff.paintings_list'))
    elif request.method == 'GET':
        form.title.data = painting.title
        form.description.data = painting.description
        form.author_id.data = painting.author_id
        form.style.data = painting.style
        form.technique.data = painting.technique
        form.width_cm.data = painting.width_cm
        form.height_cm.data = painting.height_cm
        form.year_created.data = painting.year_created
        form.price.data = painting.price
        form.stock_quantity.data = painting.stock_quantity
        form.status.data = painting.status

    return render_template('staff/painting_form.html', form=form, is_new=False, painting=painting, cart_count=get_cart_count())


@bp.route('/paintings/<int:painting_id>/archive', methods=['POST'])
@staff_required
def painting_archive(painting_id):
    """Снять картину с продажи."""
    painting = get_painting(painting_id)
    if not painting:
        flash('Картина не найдена.', 'danger')
        return redirect(url_for('staff.paintings_list'))
    archive_painting(painting, current_user)
    flash('Картина снята с продажи.', 'info')
    return redirect(url_for('staff.paintings_list'))


# ============================================================
# CRUD мастер-классов (сотрудник + админ)
# ============================================================

@bp.route('/classes')
@staff_required
def classes_list():
    """Список мастер-классов."""
    page = request.args.get('page', 1, type=int)
    classes = list_master_classes(page=page, per_page=20, upcoming_only=False)
    return render_template('staff/classes.html', classes=classes, cart_count=get_cart_count())


@bp.route('/classes/new', methods=['GET', 'POST'])
@staff_required
def class_new():
    """Создание мастер-класса."""
    form = MasterClassForm()
    if form.validate_on_submit():
        mc = create_master_class(form.data, current_user)
        flash(f'Мастер-класс «{mc.title}» создан.', 'success')
        return redirect(url_for('staff.classes_list'))
    return render_template('staff/class_form.html', form=form, is_new=True, cart_count=get_cart_count())


@bp.route('/classes/<int:mc_id>/edit', methods=['GET', 'POST'])
@staff_required
def class_edit(mc_id):
    """Редактирование мастер-класса."""
    mc = get_master_class(mc_id)
    if not mc:
        flash('Мастер-класс не найден.', 'danger')
        return redirect(url_for('staff.classes_list'))

    form = MasterClassForm()
    if form.validate_on_submit():
        update_master_class(mc, form.data)
        flash('Мастер-класс обновлён.', 'success')
        return redirect(url_for('staff.classes_list'))
    elif request.method == 'GET':
        form.title.data = mc.title
        form.description.data = mc.description
        form.instructor.data = mc.instructor
        form.scheduled_at.data = mc.scheduled_at
        form.duration_minutes.data = mc.duration_minutes
        form.capacity.data = mc.capacity
        form.price.data = mc.price
        form.room.data = mc.room

    return render_template('staff/class_form.html', form=form, is_new=False, mc=mc, cart_count=get_cart_count())


@bp.route('/classes/<int:mc_id>/group')
@staff_required
def class_group(mc_id):
    """Список записанных на мастер-класс."""
    mc = get_master_class(mc_id)
    if not mc:
        flash('Мастер-класс не найден.', 'danger')
        return redirect(url_for('staff.classes_list'))
    enrollments = get_enrollments_for_class(mc_id)
    return render_template('staff/group.html', mc=mc, enrollments=enrollments, cart_count=get_cart_count())


@bp.route('/classes/<int:mc_id>/attendance', methods=['POST'])
@staff_required
def class_attendance(mc_id):
    """Отметка посещения."""
    user_id = request.form.get('user_id', type=int)
    attended = request.form.get('attended') == 'true'
    if user_id:
        mark_attendance(mc_id, user_id, attended)
        flash('Посещение отмечено.', 'success')
    return redirect(url_for('staff.class_group', mc_id=mc_id))


# ============================================================
# Запись клиента на МК (login_required — для клиентов)
# ============================================================

@bp.route('/enroll/<int:mc_id>', methods=['POST'])
@login_required
def enroll(mc_id):
    """Запись клиента на мастер-класс (из расписания)."""
    from app.services.enrollment_service import enroll as do_enroll
    enrollment, msg = do_enroll(current_user.id, mc_id)
    if enrollment:
        flash(msg, 'success')
    else:
        flash(msg, 'danger')
    return redirect(request.referrer or url_for('main.classes'))


# ============================================================
# Журнал аудита (только админ)
# ============================================================

@bp.route('/security/logs')
@admin_required
def security_logs():
    """Журнал аудита с фильтрами и пагинацией."""
    from app.models.audit import AuditLog
    page = request.args.get('page', 1, type=int)
    action = request.args.get('action', '', type=str)
    severity = request.args.get('severity', '', type=str)

    query = AuditLog.query
    if action:
        query = query.filter(AuditLog.action == action)
    if severity:
        query = query.filter(AuditLog.severity == severity)
    query = query.order_by(AuditLog.created_at.desc())
    logs = query.paginate(page=page, per_page=50, error_out=False)

    # Уникальные действия для фильтра
    actions = db.session.query(AuditLog.action).distinct().all()
    actions = sorted([a[0] for a in actions])

    return render_template(
        'staff/security_logs.html',
        logs=logs, actions=actions,
        action=action, severity=severity,
        cart_count=get_cart_count(),
    )


# ============================================================
# Управление пользователями (только админ)
# ============================================================

@bp.route('/users')
@admin_required
def users_list():
    """Список пользователей."""
    from app.models.user import User
    page = request.args.get('page', 1, type=int)
    users = User.query.order_by(User.id).paginate(page=page, per_page=30, error_out=False)
    return render_template(
        'staff/users.html', users=users, cart_count=get_cart_count(),
    )


@bp.route('/users/<int:user_id>/role', methods=['POST'])
@admin_required
def user_role(user_id):
    """Смена роли пользователя."""
    from app.models.user import User
    user = db.session.get(User, user_id)
    if not user:
        flash('Пользователь не найден.', 'danger')
        return redirect(url_for('staff.users_list'))

    new_role = request.form.get('role')
    valid_roles = [r.value for r in UserRole]
    if new_role not in valid_roles:
        flash('Недопустимая роль.', 'danger')
        return redirect(url_for('staff.users_list'))

    old_role = user.role
    user.role = new_role
    db.session.commit()

    log_event(
        AuditAction.ROLE_CHANGED,
        entity_type='user', entity_id=user_id,
        details={'old_role': old_role, 'new_role': new_role},
    )
    flash(f'Роль изменена: {old_role} → {new_role}.', 'success')
    return redirect(url_for('staff.users_list'))


@bp.route('/users/<int:user_id>/block', methods=['POST'])
@admin_required
def user_block(user_id):
    """Блокировка/разблокировка пользователя."""
    from app.models.user import User
    user = db.session.get(User, user_id)
    if not user:
        flash('Пользователь не найден.', 'danger')
        return redirect(url_for('staff.users_list'))

    if user.id == current_user.id:
        flash('Нельзя заблокировать себя.', 'danger')
        return redirect(url_for('staff.users_list'))

    user.is_active = not user.is_active
    db.session.commit()

    log_event(
        AuditAction.USER_BLOCKED if not user.is_active else AuditAction.LOGIN_OK,
        entity_type='user', entity_id=user_id,
        details={'is_active': user.is_active},
    )
    flash(
        f'Пользователь {"заблокирован" if not user.is_active else "разблокирован"}.',
        'info',
    )
    return redirect(url_for('staff.users_list'))


@bp.route('/users/<int:user_id>/sessions/revoke', methods=['POST'])
@admin_required
def revoke_sessions(user_id):
    """Принудительный отзыв всех сессий пользователя."""
    from app.security.sessions import revoke_all_user_sessions
    count = revoke_all_user_sessions(user_id)
    log_event(
        AuditAction.SESSION_REVOKED,
        entity_type='user', entity_id=user_id,
        details={'sessions_revoked': count},
    )
    flash(f'Отозвано сессий: {count}.', 'info')
    return redirect(url_for('staff.users_list'))
