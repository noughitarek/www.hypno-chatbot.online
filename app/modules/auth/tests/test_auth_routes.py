"""
Auth route tests — HTTP layer only.
Uses the client fixture from tests/conftest.py.
"""
import pytest
from app.modules.auth.services.auth_service import register, verify_email
from app.modules.auth.models.user import User


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def unverified_user(db):
    return register(email="unverified@test.com", password="password123")


@pytest.fixture
def verified_user(db):
    user = register(email="verified@test.com", password="password123")
    user.is_verified = True
    db.session.commit()
    return user


# ── Register ──────────────────────────────────────────────────────────────────

def test_register_page_loads(client):
    r = client.get("/auth/register")
    assert r.status_code == 200
    assert b"Create account" in r.data


def test_register_post_success(client, db):
    r = client.post("/auth/register", data={
        "email":     "brand@new.com",
        "password":  "password123",
        "password2": "password123",
    }, follow_redirects=True)
    assert r.status_code == 200
    assert b"verify" in r.data.lower()


def test_register_password_mismatch(client, db):
    r = client.post("/auth/register", data={
        "email":     "mismatch@test.com",
        "password":  "password123",
        "password2": "different",
    })
    assert b"do not match" in r.data.lower()


def test_register_duplicate_email(client, db, verified_user):
    r = client.post("/auth/register", data={
        "email":     "verified@test.com",
        "password":  "password123",
        "password2": "password123",
    })
    assert b"already exists" in r.data.lower()


def test_register_missing_fields(client, db):
    r = client.post("/auth/register", data={"email": "", "password": ""})
    assert b"required" in r.data.lower()


# ── Email verification ────────────────────────────────────────────────────────

def test_verify_email_valid_token(client, db, unverified_user):
    r = client.get(
        f"/auth/verify/{unverified_user.verification_token}",
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert b"verified" in r.data.lower()
    db.session.refresh(unverified_user)
    assert unverified_user.is_verified is True


def test_verify_email_invalid_token(client):
    r = client.get("/auth/verify/not-a-real-token", follow_redirects=True)
    assert b"invalid" in r.data.lower()


def test_resend_verification_page_loads(client):
    r = client.get("/auth/resend-verification")
    assert r.status_code == 200


def test_resend_verification_post(client, db, unverified_user):
    r = client.post("/auth/resend-verification", data={
        "email": unverified_user.email,
    }, follow_redirects=True)
    assert r.status_code == 200
    # Always shows generic message — never leaks existence
    assert b"link has been sent" in r.data.lower()


# ── Login / logout ────────────────────────────────────────────────────────────

def test_login_page_loads(client):
    r = client.get("/auth/login")
    assert r.status_code == 200
    assert b"Log in" in r.data


def test_login_success_redirects_to_dashboard(client, db, verified_user):
    r = client.post("/auth/login", data={
        "email":    "verified@test.com",
        "password": "password123",
    }, follow_redirects=True)
    assert r.status_code == 200
    assert b"Welcome" in r.data


def test_login_wrong_password(client, db, verified_user):
    r = client.post("/auth/login", data={
        "email":    "verified@test.com",
        "password": "wrongpassword",
    })
    assert b"Invalid" in r.data


def test_login_unverified_user_blocked(client, db, unverified_user):
    r = client.post("/auth/login", data={
        "email":    "unverified@test.com",
        "password": "password123",
    })
    assert b"verify" in r.data.lower()


def test_login_remember_me_sets_cookie(client, db, verified_user):
    r = client.post("/auth/login", data={
        "email":       "verified@test.com",
        "password":    "password123",
        "remember_me": "on",
    })
    # Flask-Login sets a remember_token cookie when remember=True
    assert any("remember_token" in c for c in r.headers.getlist("Set-Cookie"))


def test_logout_clears_session(client, db, verified_user):
    client.post("/auth/login", data={
        "email":    "verified@test.com",
        "password": "password123",
    })
    r = client.post("/auth/logout", follow_redirects=True)
    assert r.status_code == 200
    assert b"logged out" in r.data.lower()


# ── Dashboard ─────────────────────────────────────────────────────────────────

def test_dashboard_requires_login(client):
    r = client.get("/auth/dashboard")
    # Should redirect to login
    assert r.status_code in (302, 401)


def test_dashboard_accessible_when_logged_in(client, db, verified_user):
    client.post("/auth/login", data={
        "email":    "verified@test.com",
        "password": "password123",
    })
    r = client.get("/auth/dashboard")
    assert r.status_code == 200
    assert b"Welcome" in r.data


# ── Password reset ────────────────────────────────────────────────────────────

def test_forgot_password_page_loads(client):
    r = client.get("/auth/forgot-password")
    assert r.status_code == 200


def test_forgot_password_post_always_succeeds(client, db):
    # Never leaks whether the email exists
    r = client.post("/auth/forgot-password", data={
        "email": "nobody@test.com",
    }, follow_redirects=True)
    assert r.status_code == 200
    assert b"link has been sent" in r.data.lower()


def test_reset_password_page_loads(client):
    r = client.get("/auth/reset-password/some-token")
    assert r.status_code == 200


def test_reset_password_invalid_token(client, db):
    r = client.post("/auth/reset-password/bad-token", data={
        "password":  "newpassword123",
        "password2": "newpassword123",
    }, follow_redirects=True)
    assert b"invalid" in r.data.lower()


def test_reset_password_success(client, db, verified_user):
    from app.modules.auth.services.auth_service import request_password_reset, get_user_by_email
    request_password_reset(verified_user.email)
    db.session.refresh(verified_user)

    r = client.post(
        f"/auth/reset-password/{verified_user.reset_token}",
        data={"password": "newpassword123", "password2": "newpassword123"},
        follow_redirects=True,
    )
    assert r.status_code == 200
    assert b"updated" in r.data.lower()
    db.session.refresh(verified_user)
    assert verified_user.check_password("newpassword123")
