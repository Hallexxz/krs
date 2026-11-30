# Пакет services — бизнес-логика и транзакции.
from app.services.user_service import (
    register_user, authenticate_user, logout_current_user,
    update_profile, change_password,
)
from app.services.catalog_service import (
    list_paintings, get_painting, get_all_styles, list_authors,
    create_painting, update_painting, archive_painting,
)
from app.services.classes_service import (
    list_master_classes, get_master_class, get_enrolled_count,
    create_master_class, update_master_class,
    mark_attendance, get_enrollments_for_class,
)
from app.services.cart_service import (
    get_cart, add_to_cart, update_cart_item, remove_from_cart,
    clear_cart, get_cart_details, get_cart_count,
)
from app.services.order_service import (
    checkout, get_order, get_user_orders, cancel_order,
)
from app.services.enrollment_service import (
    enroll, cancel_enrollment, get_user_enrollments,
)
from app.services.payment_service import (
    process_payment, get_payment_for_order, get_masked_card,
)
