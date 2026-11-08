"""
Экземпляры расширений Flask.

Объявляются здесь (а не в __init__.py), чтобы избежать циклических импортов.
Инициализация происходит в create_app() через init_app(app).
"""
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

# ORM — объектно-реляционное отображение (параметризованные запросы)
db = SQLAlchemy()

# Хеширование паролей (Bcrypt)
bcrypt = Bcrypt()

# Управление сессиями и входом пользователей
login_manager = LoginManager()
login_manager.login_view = 'auth.login'
login_manager.login_message = 'Для доступа к этой странице необходимо войти.'
login_manager.login_message_category = 'info'

# Защита от CSRF-атак во всех формах
csrf = CSRFProtect()
