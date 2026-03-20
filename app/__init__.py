from flask import Flask
from jinja2 import ChoiceLoader, FileSystemLoader
from pathlib import Path

from app.extensions import init_extensions
from app.core.loader import load_all_modules
from app.core.middleware.logging import register as register_logging

from app.core.registry import registry

def create_app(config_name: str = None) -> Flask:
    
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder=str(Path(__file__).parent.parent / "static"),  # → project root /static
        static_url_path="/static",
    )
    
    # ── Config ────────────────────────────────────────────────────────────────
    _load_config(app, config_name)

    # ── Extensions ────────────────────────────────────────────────────────────
    init_extensions(app)

    # ── Modules (auto-discovery) ───────────────────────────────────────────────
    load_all_modules(app)
    
    @app.context_processor
    def inject_nav():
        from flask_login import current_user
        from collections import OrderedDict
        from app.modules.auth.models.role import RoleType
        from flask_babel import get_locale

        items = []
        for module in registry.all():
            nav = module.meta.get("nav")
            if not nav:
                continue

            entries = nav if isinstance(nav, list) else [nav]

            for entry in entries:
                required_type = entry.get("requires_type")
                required_perm = entry.get("requires_permission")

                if not current_user.is_authenticated:
                    continue

                # Check role type if declared
                if required_type:
                    try:
                        needed = RoleType[required_type]
                        if not any(r.type == needed for r in current_user.roles):
                            continue
                    except KeyError:
                        continue

                # Check permission if declared
                if required_perm and not current_user.has_permission(required_perm):
                    continue

                items.append(entry)

        items.sort(key=lambda x: x.get("order", 99))

        sections = OrderedDict()
        for item in items:
            section = item.get("section", "Other")
            if section not in sections:
                sections[section] = []
            sections[section].append(item)

        rtl_languages = app.config.get('RTL_LANGUAGES', ['ar', 'he', 'fa'])
        current_locale = str(get_locale()) 

            
        return {
            "nav_items": items,
            "nav_sections": sections,
            "get_locale": get_locale,
            "current_locale": current_locale,
            "is_rtl": current_locale in rtl_languages,
        }

    # ── Template loader (global overrides module templates) ───────────────────
    _configure_template_loader(app)

    # ── Global app-level middleware ────────────────────────────────────────────
    register_logging(app)

    _configure_file_logging(app) 

    # ── Login manager config ───────────────────────────────────────────────────
    from app.extensions import login_manager
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "info"

    @app.route('/set-language/<lang>')
    def set_language(lang):
        from flask import session, redirect, request
        if lang in app.config.get('LANGUAGES', ['en']):
            session['lang'] = lang
        return redirect(request.referrer or '/')
    
    return app


def _load_config(app: Flask, config_name: str = None):
    import os
    env = config_name or os.getenv("FLASK_ENV", "development")
    configs = {
        "development": "config.development.DevelopmentConfig",
        "production":  "config.production.ProductionConfig",
        "testing":     "config.testing.TestingConfig",
    }
    app.config.from_object(configs.get(env, configs["development"]))


def _configure_template_loader(app: Flask):
    """
    ChoiceLoader checks loaders in order:
      1. app/templates/          — global, highest priority
      2. app/modules/*/templates/ — each module's own templates
    A global template with the same namespaced path silently overrides a module one.
    """
    modules_dir = Path(__file__).parent / "modules"
    module_loaders = [
        FileSystemLoader(str(tpl))
        for tpl in modules_dir.glob("*/templates")
        if tpl.is_dir()
    ]
    app.jinja_loader = ChoiceLoader([app.jinja_loader, *module_loaders])

def _configure_file_logging(app: Flask):
    import os
    import logging
    from logging.handlers import TimedRotatingFileHandler

    if app.config.get("TESTING"):
        return

    log_dir   = app.config.get("LOG_DIR", "logs")
    log_file  = app.config.get("LOG_FILE", "app.log")
    log_level = getattr(logging, app.config.get("LOG_LEVEL", "INFO").upper(), logging.INFO)
    log_days  = int(app.config.get("LOG_RETENTION_DAYS", 30))  # ← keep last N days

    log_path = os.path.join(app.root_path, "..", log_dir)
    os.makedirs(log_path, exist_ok=True)
    full_path = os.path.join(log_path, log_file)

    handler = TimedRotatingFileHandler(
        full_path,
        when="midnight",        # rotate at midnight
        interval=1,             # every 1 day
        backupCount=log_days,   # keep last N files, delete the rest automatically
        encoding="utf-8",
        utc=True,
    )

    handler.setLevel(log_level)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)-8s %(name)s  %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    ))

    logging.root.setLevel(log_level)
    logging.root.addHandler(handler)

    app.logger.info("File logging initialised → %s (retaining %d days)", full_path, log_days)