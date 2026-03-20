"""
Per-route auth decorators — import and apply directly on controller functions.

Usage:
    from app.core.middleware.auth import require_auth, require_role

    @require_auth
    def my_view(): ...

    @require_auth
    @require_role("admin")
    def admin_view(): ...
"""
from functools import wraps
from flask import abort, g, request
from flask_login import current_user as session_user
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity


def require_auth(f):
    """
    Accepts either a valid session (flask-login) or a JWT Bearer token.
    Sets g.current_user_id for downstream use.
    """
    @wraps(f)
    def decorated(*args, **kwargs):
        # 1. Try JWT first (Authorization: Bearer <token>)
        if request.headers.get("Authorization", "").startswith("Bearer "):
            try:
                verify_jwt_in_request()
                g.current_user_id = get_jwt_identity()
                g.auth_method = "jwt"
                return f(*args, **kwargs)
            except Exception:
                abort(401)

        # 2. Fall back to session login
        if session_user.is_authenticated:
            g.current_user_id = session_user.id
            g.auth_method = "session"
            return f(*args, **kwargs)

        abort(401)
    return decorated


def require_role(*roles: str):
    """Must be used after @require_auth."""
    def decorator(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            # Delegate role resolution to the users module via flask-login
            if not session_user.is_authenticated or session_user.role not in roles:
                abort(403)
            return f(*args, **kwargs)
        return decorated
    return decorator
