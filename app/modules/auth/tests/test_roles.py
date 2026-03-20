"""
Role & permission unit tests.
"""
import pytest
import uuid
from app.modules.auth.models.role import Permission, Role
from app.modules.auth.services.auth_service import register, seed_roles


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def seeded(app, db):
    # Use the same session as the db fixture — no nested app_context
    with app.app_context():
        seed_roles()
        db.session.commit()


@pytest.fixture
def user_with_role(app, db, seeded):
    with app.app_context():
        user = register(email="roletest@test.com", password="password123")
        user.is_verified = True
        role = Role.query.filter_by(name="editor").first()
        user.add_role(role)
        db.session.commit()
        return {"id": str(user.id), "email": user.email}


# ── Seeding ───────────────────────────────────────────────────────────────────

def test_seed_roles_creates_default_roles(app, db, seeded):
    with app.app_context():
        assert Role.query.filter_by(name="user").first()   is not None
        assert Role.query.filter_by(name="editor").first() is not None
        assert Role.query.filter_by(name="admin").first()  is not None


def test_seed_roles_is_idempotent(app, db, seeded):
    with app.app_context():
        seed_roles()
        db.session.commit()
        assert Role.query.filter_by(name="admin").count() == 1


def test_seed_roles_creates_permissions(app, db, seeded):
    with app.app_context():
        assert Permission.query.filter_by(name="users:read").first()   is not None
        assert Permission.query.filter_by(name="admin:access").first() is not None


# ── has_role ──────────────────────────────────────────────────────────────────

def test_has_role_true(app, db, user_with_role):
    from app.modules.auth.models.user import User
    with app.app_context():
        user = db.session.get(User, uuid.UUID(user_with_role["id"]))
        assert user.has_role("editor") is True


def test_has_role_false(app, db, user_with_role):
    from app.modules.auth.models.user import User
    with app.app_context():
        user = db.session.get(User, uuid.UUID(user_with_role["id"]))
        assert user.has_role("admin") is False


def test_has_role_any(app, db, user_with_role):
    from app.modules.auth.models.user import User
    with app.app_context():
        user = db.session.get(User, uuid.UUID(user_with_role["id"]))
        assert user.has_role("admin", "editor") is True


# ── has_permission ────────────────────────────────────────────────────────────

def test_has_permission_true(app, db, user_with_role):
    from app.modules.auth.models.user import User
    with app.app_context():
        user = db.session.get(User, uuid.UUID(user_with_role["id"]))
        assert user.has_permission("users:read")  is True
        assert user.has_permission("users:write") is True


def test_has_permission_false(app, db, user_with_role):
    from app.modules.auth.models.user import User
    with app.app_context():
        user = db.session.get(User, uuid.UUID(user_with_role["id"]))
        assert user.has_permission("admin:access") is False


# ── Role grant / revoke ───────────────────────────────────────────────────────

def test_grant_permission(app, db, seeded):
    with app.app_context():
        role = Role.query.filter_by(name="user").first()
        perm = Permission.query.filter_by(name="users:write").first()
        role.grant(perm)
        db.session.commit()
        role = Role.query.filter_by(name="user").first()
        assert perm.name in [p.name for p in role.permissions]


def test_revoke_permission(app, db, seeded):
    with app.app_context():
        role = Role.query.filter_by(name="editor").first()
        perm = Permission.query.filter_by(name="users:write").first()
        role.revoke(perm)
        db.session.commit()
        role = Role.query.filter_by(name="editor").first()
        assert perm.name not in [p.name for p in role.permissions]


def test_grant_permission_idempotent(app, db, seeded):
    with app.app_context():
        role = Role.query.filter_by(name="user").first()
        perm = Permission.query.filter_by(name="users:read").first()
        role.grant(perm)
        role.grant(perm)
        db.session.commit()
        role = Role.query.filter_by(name="user").first()
        assert [p.name for p in role.permissions].count("users:read") == 1


# ── add_role / remove_role ────────────────────────────────────────────────────

def test_add_and_remove_role(app, db, seeded):
    with app.app_context():
        user = register(email="addrole@test.com", password="password123")
        admin = Role.query.filter_by(name="admin").first()
        user.add_role(admin)
        db.session.commit()
        user_id = uuid.UUID(str(user.id))

    with app.app_context():
        from app.modules.auth.models.user import User
        user = db.session.get(User, user_id)
        assert user.has_role("admin")
        user.remove_role(Role.query.filter_by(name="admin").first())
        db.session.commit()

    with app.app_context():
        from app.modules.auth.models.user import User
        user = db.session.get(User, user_id)
        assert not user.has_role("admin")