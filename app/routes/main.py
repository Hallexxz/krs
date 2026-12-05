"""
Маршруты главной зоны: каталог, детали, мастер-классы, о проекте.
"""
from flask import Blueprint, render_template, request
from app.services.catalog_service import list_paintings, get_painting, get_all_styles
from app.services.classes_service import list_master_classes, get_master_class, get_enrolled_count
from app.services.cart_service import get_cart_count

bp = Blueprint('main', __name__)


@bp.route('/')
def index():
    """Главная страница: витрина + ближайшие мастер-классы."""
    paintings = list_paintings(page=1, per_page=8)
    classes = list_master_classes(page=1, per_page=4)
    return render_template(
        'main/index.html',
        paintings=paintings,
        classes=classes,
        cart_count=get_cart_count(),
    )


@bp.route('/catalog')
def catalog():
    """Каталог картин с пагинацией, фильтрами и сортировкой."""
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '', type=str)
    style = request.args.get('style', '', type=str)
    sort = request.args.get('sort', 'new', type=str)
    styles = get_all_styles()
    paintings = list_paintings(
        page=page, per_page=12, search=search or None,
        style=style or None, sort=sort,
    )
    return render_template(
        'main/catalog.html',
        paintings=paintings, styles=styles,
        search=search, style=style, sort=sort,
        cart_count=get_cart_count(),
    )


@bp.route('/catalog/<int:painting_id>')
def painting_detail(painting_id):
    """Детальная страница картины."""
    painting = get_painting(painting_id)
    if not painting or not painting.is_published:
        return render_template('errors/404.html'), 404
    return render_template(
        'main/painting_detail.html',
        painting=painting,
        cart_count=get_cart_count(),
    )


@bp.route('/classes')
def classes():
    """Расписание мастер-классов."""
    page = request.args.get('page', 1, type=int)
    classes_page = list_master_classes(page=page, per_page=10)
    return render_template(
        'main/classes.html',
        classes=classes_page,
        cart_count=get_cart_count(),
    )


@bp.route('/classes/<int:mc_id>')
def class_detail(mc_id):
    """Детальная страница мастер-класса."""
    mc = get_master_class(mc_id)
    if not mc:
        return render_template('errors/404.html'), 404
    enrolled = get_enrolled_count(mc_id)
    free = mc.capacity - enrolled
    return render_template(
        'main/class_detail.html',
        mc=mc, enrolled=enrolled, free=free,
        cart_count=get_cart_count(),
    )


@bp.route('/about')
def about():
    """Страница о проекте."""
    return render_template(
        'main/about.html',
        cart_count=get_cart_count(),
    )
