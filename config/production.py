import os
from config.default import DefaultConfig


class ProductionConfig(DefaultConfig):
    DEBUG = False
    TESTING = False

    SECRET_KEY = os.environ["SECRET_KEY"]          # must be set — fail fast
    JWT_SECRET_KEY = os.environ["JWT_SECRET_KEY"]

    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 300,
        "pool_size": 10,
        "max_overflow": 20,
    }

    JWT_COOKIE_SECURE = True
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_SAMESITE = "Strict"
    
    SERVER_NAME = os.environ["SERVER_NAME"] 