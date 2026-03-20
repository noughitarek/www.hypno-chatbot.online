"""
All Flask extension singletons live here.
Import from this module everywhere — never instantiate extensions elsewhere.
"""
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_jwt_extended import JWTManager
from flask_caching import Cache
from flask_mail import Mail
from celery import Celery
from flask_babel import Babel

db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
jwt = JWTManager()
cache = Cache()
celery = Celery()
mail = Mail()
babel = Babel()


def init_extensions(app):
    """Called by create_app() after configuration is loaded."""
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    jwt.init_app(app)
    cache.init_app(app)
    _configure_celery(app)
    mail.init_app(app)
    babel.init_app(app, locale_selector=_get_locale)

def _get_locale():
    """
    Language resolution order:
      1. Session (manual toggle — not built yet, but wired)
      2. Browser Accept-Language header
    Add DB user preference here later between 1 and 2.
    """
    from flask import session, request, current_app
    if 'lang' in session:
        lang = session['lang']
        if lang in current_app.config.get('LANGUAGES', ['en']):
            return lang
    return request.accept_languages.best_match(
        current_app.config.get('LANGUAGES', ['en'])
    )

def _configure_celery(app):
    celery.conf.update(
        broker_url=app.config["CELERY_BROKER_URL"],
        result_backend=app.config["CELERY_RESULT_BACKEND"],
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
    )

    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)

    celery.Task = ContextTask
