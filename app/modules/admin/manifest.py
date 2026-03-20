from flask_babel import lazy_gettext as _l

MODULE = {
    "name": "admin",
    "version": "1.0.0",
    "depends": ["auth"],
    "enabled": True,
    "meta": {
        "description": "Admin panel.",
        "nav": [
            {
                "label": _l("Dashboard"),
                "url_for": "admin.dashboard",
                "icon": "squares-four",
                "section": _l("Main"),
                "order": 1,
                "requires_role": "admin",
                "requires_permission": "admin:access",
            },
            {
                "label": _l("Users"),
                "url_for": "admin.users",
                "icon": "users",
                "section": _l("Access"),
                "order": 2,
                "requires_role": "admin",
                "requires_permission": "admin:access",
            },
            {
                "label": _l("Roles & permissions"),
                "url_for": "admin.roles",
                "icon": "shield-check",
                "section": _l("Access"),
                "order": 3,
                "requires_role": "admin",
                "requires_permission": "roles:manage",
            },
            {
                "label": _l("System logs"),
                "url_for": "admin.logs",
                "icon": "scroll",
                "section": _l("Access"),
                "order": 4,
                "requires_role": "admin",
                "requires_permission": "logs:read",
            },
            {
                "label": _l("Settings"),
                "url_for": "admin.settings",
                "icon": "gear",
                "section": _l("Config"),
                "order": 5,
                "requires_role": "admin",
                "requires_permission": "admin:access",
            },
        ],
    },
}