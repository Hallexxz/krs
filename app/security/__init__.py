# Пакет security — модули защиты приложения.
#
# Этап A: crypto, types
# Этап B: audit, passwords, sessions, ratelimit, rbac
from app.security.crypto import (
    encrypt, decrypt, mask_phone, mask_card, init_crypto,
)
from app.security.types import EncryptedText
from app.security.audit import log_event
from app.security.passwords import (
    hash_password, check_password, validate_password, is_common_password,
)
from app.security.sessions import (
    hash_token, create_session, revoke_session,
    revoke_all_user_sessions, cleanup_expired_sessions, setup_login_manager,
)
from app.security.ratelimit import (
    check_ip_rate_limit, is_account_locked, record_failed_login,
    reset_failed_login, is_ip_rate_limited, get_lockout_remaining,
)
from app.security.rbac import (
    roles_required, admin_required, staff_required,
    owner_or_admin, is_safe_url,
)
