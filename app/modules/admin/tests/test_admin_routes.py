import pytest
import uuid
from app.modules.auth.services.auth_service import register, seed_roles
from app.modules.auth.models.role import Role


@pytest.fixture
def seeded(app):
    with app.app_context():
        seed_roles()


@pytest.fixture
def admin_user(app, db, seeded):
    with app.app_context():
        user = register(email="admin@test.com", password="password123")
        user.is_verified = True
        user.add_role(Role.query.filter_by(name="admin").first())
        db.session.commit()
        return {"id": str(user.id), "email": user.email}


@pytest.fixture
def plain_user(app, db, seeded):
    with app.app_context():
        user = register(email="plain@test.com", password="password123")
        user.is_verified = True
        db.session.commit()
        return {"id": str(user.id), "email": user.email}


@pytest.fixture
def admin_client(client, admin_user):
    client.post("/auth/login", data={"email": "admin@test.com", "password": "password123"})
    return client


@pytest.fixture
def plain_client(client, plain_user):
    client.post("/auth/login", data={"email": "plain@test.com", "password": "password123"})
    return client


# ── Access control ─────────────────────────────────────────────────────────────

def test_dashboard_requires_login(client):
    assert client.get("/admin/").status_code in (302, 401)

def test_dashboard_blocked_for_plain_user(plain_client):
    r = plain_client.get("/admin/", follow_redirects=True)
    assert b"permission" in r.data.lower()

def test_dashboard_accessible_for_admin(admin_client):
    r = admin_client.get("/admin/")
    assert r.status_code == 200
    assert b"Dashboard" in r.data


# ── Stats ──────────────────────────────────────────────────────────────────────

def test_dashboard_shows_stats(admin_client):
    r = admin_client.get("/admin/")
    assert b"Total users" in r.data
    assert b"Active"      in r.data
    assert b"Verified"    in r.data


# ── Module nav cards ───────────────────────────────────────────────────────────

def test_dashboard_shows_module_cards(admin_client):
    r = admin_client.get("/admin/")
    assert b"User Management" in r.data
    assert b"Roles"           in r.data
    assert b"System Logs"     in r.data
    assert b"Settings"        in r.data


# ── Coming soon placeholders ───────────────────────────────────────────────────

def test_roles_coming_soon(admin_client):
    r = admin_client.get("/admin/roles")
    assert r.status_code == 200
    assert b"not built yet" in r.data.lower()

def test_logs_coming_soon(admin_client):
    assert admin_client.get("/admin/logs").status_code == 200

def test_settings_coming_soon(admin_client):
    assert admin_client.get("/admin/settings").status_code == 200


# ── Users module ───────────────────────────────────────────────────────────────

def test_users_list_loads(admin_client):
    assert admin_client.get("/admin/users").status_code == 200

def test_users_list_shows_user(admin_client, plain_user):
    r = admin_client.get("/admin/users")
    assert plain_user["email"].encode() in r.data

def test_user_detail_loads(admin_client, plain_user):
    r = admin_client.get(f"/admin/users/{plain_user['id']}")
    assert r.status_code == 200

def test_user_edit_loads(admin_client, plain_user):
    r = admin_client.get(f"/admin/users/{plain_user['id']}/edit")
    assert r.status_code == 200

def test_user_update(admin_client, plain_user, db, app):
    from app.modules.auth.models.user import User
    admin_client.post(
        f"/admin/users/{plain_user['id']}/edit",
        data={"first_name": "Updated", "last_name": "Name",
              "is_active": "1", "is_verified": "1"},
        follow_redirects=True,
    )
    with app.app_context():
        user = db.session.get(User, uuid.UUID(plain_user["id"]))
        assert user.first_name == "Updated"

def test_user_delete_and_restore(admin_client, plain_user, db, app):
    from app.modules.auth.models.user import User

    # Both HTTP calls first, outside any context
    admin_client.post(f"/admin/users/{plain_user['id']}/delete", follow_redirects=True)

    with app.app_context():
        user = db.session.get(User, uuid.UUID(plain_user["id"]))
        assert user.is_deleted is True

    admin_client.post(f"/admin/users/{plain_user['id']}/restore", follow_redirects=True)

    with app.app_context():
        user = db.session.get(User, uuid.UUID(plain_user["id"]))
        assert user.is_deleted is False

def test_admin_cannot_delete_self(admin_client, admin_user):
    r = admin_client.post(
        f"/admin/users/{admin_user['id']}/delete",
        follow_redirects=True,
    )
    assert b"cannot deactivate your own account" in r.data.lower()