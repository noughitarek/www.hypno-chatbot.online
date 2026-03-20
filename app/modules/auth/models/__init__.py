# Importing here ensures SQLAlchemy Base sees all mappers
# when the loader does: importlib.import_module("app.modules.auth.models")
from app.modules.auth.models.user import User
from app.modules.auth.models.role import Role, Permission, user_roles, role_permissions

__all__ = ["User", "Role", "Permission", "user_roles", "role_permissions"]
