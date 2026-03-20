from flask_babel import lazy_gettext as _l

MODULE = {
    "name": "mailer",
    "version": "1.0.0",
    "depends": ["auth"],
    "enabled": True,
    "meta": {
        "description": _l("SMTP email delivery — handles all auth.send_* bus events."),
    },
}