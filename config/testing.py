from config.default import DefaultConfig


class TestingConfig(DefaultConfig):
    TESTING = True
    DEBUG = True

    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}

    CACHE_TYPE = "SimpleCache"

    # Disable CSRF and login requirements in tests
    WTF_CSRF_ENABLED = False
    LOGIN_DISABLED = False

    # Fast token expiry for testing
    from datetime import timedelta
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=5)

    CELERY_TASK_ALWAYS_EAGER = True     # run tasks synchronously
    CELERY_TASK_EAGER_PROPAGATES = True

    SERVER_NAME = "localhost"