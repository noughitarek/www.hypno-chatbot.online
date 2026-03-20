"""
Mailer module tests — verifies that bus events trigger mail.send().
"""
import pytest
from unittest.mock import patch, MagicMock
from app.core.event_bus import bus


def test_verification_email_fires_on_event(app):
    with app.app_context():
        with patch("app.modules.mailer.hooks.mail") as mock_mail:
            mock_mail.send = MagicMock()
            bus.emit(
                "auth.send_verification_email",
                to="user@test.com",
                name="Alice",
                url="http://localhost/auth/verify/abc123",
            )
            mock_mail.send.assert_called_once()
            msg = mock_mail.send.call_args[0][0]
            assert msg.recipients == ["user@test.com"]
            assert "verify" in msg.subject.lower()


def test_reset_email_fires_on_event(app):
    with app.app_context():
        with patch("app.modules.mailer.hooks.mail") as mock_mail:
            mock_mail.send = MagicMock()
            bus.emit(
                "auth.send_reset_email",
                to="user@test.com",
                name="Alice",
                url="http://localhost/auth/reset-password/abc123",
            )
            mock_mail.send.assert_called_once()
            msg = mock_mail.send.call_args[0][0]
            assert msg.recipients == ["user@test.com"]
            assert "reset" in msg.subject.lower()


def test_send_failure_does_not_raise(app):
    """Mail errors must be swallowed — never crash the request."""
    with app.app_context():
        with patch("app.modules.mailer.hooks.mail") as mock_mail:
            mock_mail.send.side_effect = Exception("SMTP timeout")
            # Should not raise
            bus.emit(
                "auth.send_verification_email",
                to="user@test.com",
                name="Alice",
                url="http://localhost/auth/verify/abc123",
            )