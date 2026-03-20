from config.default import DefaultConfig


class DevelopmentConfig(DefaultConfig):
    DEBUG = True
    TEMPLATES_AUTO_RELOAD = True
    SQLALCHEMY_ECHO = False             # set True to log all SQL

    # Use simple cache in dev if Redis isn't running
    CACHE_TYPE = "SimpleCache"

    JWT_COOKIE_SECURE = False
    SESSION_COOKIE_SECURE = False

    SERVER_NAME = "localhost:5000"
