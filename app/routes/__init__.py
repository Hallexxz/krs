# Пакет routes — blueprint'ы по зонам.
from app.routes.main import bp as main_bp
from app.routes.auth import bp as auth_bp
from app.routes.cabinet import bp as cabinet_bp
from app.routes.shop import bp as shop_bp
from app.routes.staff import bp as staff_bp

__all__ = ['main_bp', 'auth_bp', 'cabinet_bp', 'shop_bp', 'staff_bp']
