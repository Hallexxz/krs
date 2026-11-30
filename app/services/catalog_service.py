"""
Сервис каталога: список картин, детали, CRUD.

Пагинация и фильтры — только через ORM (параметризованные запросы).
Сортировка — whitelist полей (защита от ORDER BY-инъекций).
"""
from datetime import datetime, timezone
from decimal import Decimal
from flask import request
from app.extensions import db
from app.models.catalog import Author, Painting
from app.models.enums import PaintingStatus
from app.security.audit import log_event
from app.models.enums import AuditAction

# Whitelist полей сортировки — защита от ORDER BY-инъекций
_SORT_MAP = {
    'new': (Painting.year_created.desc(), Painting.created_at.desc()),
    'old': (Painting.year_created.asc(), Painting.created_at.asc()),
    'price_asc': (Painting.price.asc(),),
    'price_desc': (Painting.price.desc(),),
    'title': (Painting.title.asc(),),
}


def list_paintings(page=1, per_page=12, search=None, style=None, sort='new',
                   status=None):
    """
    Получить список картин с пагинацией и фильтрами.
    Только опубликованные — для каталога.
    """
    query = Painting.query.filter(
        Painting.is_published == True,
        Painting.status == PaintingStatus.ON_SALE.value,
    )

    # Поиск по названию/описанию (ILIKE — параметризованный)
    if search:
        search_param = f'%{search}%'
        query = query.filter(
            db.or_(
                Painting.title.ilike(search_param),
                Painting.description.ilike(search_param),
            )
        )

    # Фильтр по стилю
    if style:
        query = query.filter(Painting.style == style)

    # Фильтр по статусу (для админки — все статусы)
    if status:
        query = query.filter(Painting.status == status)

    # Сортировка (whitelist)
    order_cols = _SORT_MAP.get(sort, _SORT_MAP['new'])
    for col in order_cols:
        query = query.order_by(col)

    return query.paginate(
        page=page, per_page=per_page, error_out=False,
    )


def get_painting(painting_id):
    """Получить картину по ID или None."""
    return db.session.get(Painting, painting_id)


def get_all_styles():
    """Список уникальных стилей (для фильтра)."""
    results = db.session.query(Painting.style).filter(
        Painting.style.isnot(None),
        Painting.is_published == True,
    ).distinct().all()
    return [r[0] for r in results if r[0]]


def list_authors():
    """Список всех авторов (для выпадающего списка в форме)."""
    return Author.query.order_by(Author.full_name).all()


def create_painting(form_data, published_by_user):
    """
    Создать новую картину (сотрудник/админ).
    form_data — словарь с данными из формы.
    """
    painting = Painting(
        title=form_data['title'],
        description=form_data.get('description'),
        author_id=form_data['author_id'],
        style=form_data.get('style'),
        technique=form_data.get('technique'),
        width_cm=form_data.get('width_cm'),
        height_cm=form_data.get('height_cm'),
        year_created=form_data.get('year_created'),
        price=Decimal(str(form_data['price'])),
        stock_quantity=form_data.get('stock_quantity', 1),
        status=form_data.get('status', PaintingStatus.ON_SALE.value),
        is_published=True,
        published_by=published_by_user.id,
        published_at=datetime.now(timezone.utc),
    )
    db.session.add(painting)
    db.session.commit()

    log_event(
        AuditAction.PAINTING_CREATE,
        entity_type='painting', entity_id=painting.id,
        user_id=published_by_user.id,
    )
    return painting


def update_painting(painting, form_data, updated_by_user):
    """Обновить картину (сотрудник — только свои, админ — все)."""
    painting.title = form_data['title']
    painting.description = form_data.get('description')
    painting.author_id = form_data['author_id']
    painting.style = form_data.get('style')
    painting.technique = form_data.get('technique')
    painting.width_cm = form_data.get('width_cm')
    painting.height_cm = form_data.get('height_cm')
    painting.year_created = form_data.get('year_created')
    painting.price = Decimal(str(form_data['price']))
    painting.stock_quantity = form_data.get('stock_quantity', 1)
    painting.status = form_data.get('status', PaintingStatus.ON_SALE.value)

    db.session.commit()

    log_event(
        AuditAction.PAINTING_UPDATE,
        entity_type='painting', entity_id=painting.id,
        user_id=updated_by_user.id,
    )
    return painting


def archive_painting(painting, archived_by_user):
    """Снять картину с продажи (soft delete)."""
    painting.status = PaintingStatus.ARCHIVED.value
    painting.is_published = False
    db.session.commit()

    log_event(
        AuditAction.PAINTING_ARCHIVE,
        entity_type='painting', entity_id=painting.id,
        user_id=archived_by_user.id,
    )
