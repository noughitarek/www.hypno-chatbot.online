"""
Auth service unit tests.
These tests use the db fixture from tests/conftest.py — no HTTP layer.
"""
import pytest
from app.modules.auth.services.auth_service import (
    get_user_by_email,
    login,
    register,
    request_password_reset,
    reset_password,
    verify_email,
)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def verified_user(db):
    user = register(email="verified@test.com", password="password123")
    user.is_verified = True
    db.session.commit()
    return user


# ── Registration ──────────────────────────────────────────────────────────────

def test_register_creates_user(db):
    user = register(email="new@test.com", password="password123")
    assert user.id is not None
    assert user.email == "new@test.com"
    assert user.is_verified is False
    assert user.verification_token is not None


def test_register_hashes_password(db):
    user = register(email="hash@test.com", password="password123")
    assert user.password_hash != "password123"
    assert user.check_password("password123")


def test_register_duplicate_email_raises(db):
    register(email="dup@test.com", password="password123")
    with pytest.raises(ValueError, match="already exists"):
        register(email="dup@test.com", password="password123")


def test_register_weak_password_raises(db):
    with pytest.raises(ValueError, match="8 characters"):
        register(email="weak@test.com", password="short")


def test_register_emits_event(db, mocker):
    emit = mocker.patch("app.core.event_bus.bus.emit")
    register(email="event@test.com", password="password123")
    emitted = [call.args[0] for call in emit.call_args_list]
    assert "auth.user_registered" in emitted


# ── Email verification ────────────────────────────────────────────────────────

def test_verify_email_marks_verified(db):
    user = register(email="verify@test.com", password="password123")
    verified = verify_email(user.verification_token)
    assert verified.is_verified is True
    assert verified.verification_token is None


def test_verify_email_invalid_token_raises(db):
    with pytest.raises(ValueError, match="Invalid"):
        verify_email("not-a-real-token")


def test_verify_email_used_twice_raises(db):
    user = register(email="reuse@test.com", password="password123")
    token = user.verification_token
    verify_email(token)
    with pytest.raises(ValueError):
        verify_email(token)


# ── Login ─────────────────────────────────────────────────────────────────────

def test_login_success(db, verified_user):
    user = login("verified@test.com", "password123")
    assert user.email == "verified@test.com"


def test_login_wrong_password_raises(db, verified_user):
    with pytest.raises(ValueError, match="Invalid"):
        login("verified@test.com", "wrongpassword")


def test_login_unverified_raises(db):
    register(email="unverified@test.com", password="password123")
    with pytest.raises(ValueError, match="verify your email"):
        login("unverified@test.com", "password123")


def test_login_nonexistent_email_raises(db):
    with pytest.raises(ValueError, match="Invalid"):
        login("ghost@test.com", "password123")


# ── Password reset ────────────────────────────────────────────────────────────

def test_request_reset_sets_token(db, verified_user):
    request_password_reset("verified@test.com")
    user = get_user_by_email("verified@test.com")
    assert user.reset_token is not None
    assert user.reset_token_at is not None


def test_request_reset_unknown_email_silent(db):
    # must not raise — prevents email enumeration
    request_password_reset("nobody@test.com")


def test_reset_password_success(db, verified_user):
    request_password_reset("verified@test.com")
    user = get_user_by_email("verified@test.com")
    reset_password(user.reset_token, "newpassword123")
    updated = get_user_by_email("verified@test.com")
    assert updated.check_password("newpassword123")
    assert updated.reset_token is None


def test_reset_password_invalid_token_raises(db):
    with pytest.raises(ValueError, match="Invalid"):
        reset_password("bad-token", "newpassword123")
