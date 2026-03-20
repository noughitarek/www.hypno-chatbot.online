import pytest
from app import create_app
from app.extensions import db as _db


@pytest.fixture(scope="session")
def app():
    """
    Session-scoped app — created once for the entire test run.
    pytest-flask picks this up automatically via its autouse fixture.
    """
    app = create_app("testing")
    with app.app_context():
        _db.create_all()
        yield app
        _db.drop_all()


@pytest.fixture(scope="session")
def client(app):
    return app.test_client()


@pytest.fixture(scope="session")
def cli_runner(app):
    return app.test_cli_runner()


@pytest.fixture
def db(app):
    """
    Clears all tables after each test.
    Works reliably with SQLite (which doesn't support true nested transactions).
    """
    with app.app_context():
        yield _db
        _db.session.remove()
        for table in reversed(_db.metadata.sorted_tables):
            _db.session.execute(table.delete())
        _db.session.commit()


@pytest.fixture
def auth_headers(app):
    from flask_jwt_extended import create_access_token
    with app.app_context():
        token = create_access_token(identity=1)
    return {"Authorization": f"Bearer {token}"}