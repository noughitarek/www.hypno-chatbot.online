from flask_babel import lazy_gettext as _l

MODULE = {
    "name": "auth",
    "version": "1.0.0",
    "depends": [],
    "enabled": True,
    "meta": {
        "description": _l("Authentication & authorisation — email/password, roles, permissions, "
                          "email verification, password reset, remember-me sessions."),
    },
}
