"""
Auth module hooks — subscribed to events from other modules.
Also provides the flask-login user_loader.
"""
import logging
from app.core.event_bus import bus
from app.extensions import login_manager

logger = logging.getLogger(__name__)


# ── Flask-Login user loader ───────────────────────────────────────────────────

@login_manager.user_loader
def load_user(user_id: str):
    """
    Called by Flask-Login on every request that has a session cookie.
    Returns None (not 401) if the user no longer exists — Flask-Login handles the rest.
    """
    from app.modules.auth.models.user import User
    return User.get_by_id(user_id)


# ── Event subscriptions ───────────────────────────────────────────────────────

@bus.on("auth.user_registered")
def on_user_registered(user_id: str, email: str, **_):
    logger.info("[auth] New registration: %s (id=%s)", email, user_id)


@bus.on("auth.email_verified")
def on_email_verified(user_id: str, **_):
    logger.info("[auth] Email verified for user_id=%s", user_id)


@bus.on("auth.user_logged_in")
def on_user_logged_in(user_id: str, **_):
    logger.debug("[auth] Login: user_id=%s", user_id)


@bus.on("auth.password_reset")
def on_password_reset(user_id: str, **_):
    logger.info("[auth] Password reset: user_id=%s", user_id)


# ── Default mail handlers (log only — replace with real mailer module) ────────

@bus.on("auth.send_verification_email")
def handle_verification_email(to: str, name: str, url: str, **_):
    """
    Default handler — just logs.
    A 'mailer' module can override this by subscribing to the same event
    and doing the actual SMTP/SES/etc. sending.
    """
    logger.info("[auth] Verification email → %s | url=%s", to, url)


@bus.on("auth.send_reset_email")
def handle_reset_email(to: str, name: str, url: str, **_):
    logger.info("[auth] Password reset email → %s | url=%s", to, url)
