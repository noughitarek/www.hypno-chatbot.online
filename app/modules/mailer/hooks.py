"""
Mailer module hooks.
Subscribes to auth mail events and delivers real emails via Flask-Mail + SMTP.
Loads after auth (manifest depends = ["auth"]) so these handlers run
alongside auth's built-in stub loggers — both fire, which is fine.
"""
import logging
from flask_mail import Message
from app.core.event_bus import bus
from app.extensions import mail
from flask_babel import lazy_gettext as _l

logger = logging.getLogger(__name__)


@bus.on("auth.send_verification_email")
def send_verification_email(to: str, name: str, url: str, **_):
    subject = str(_l('Verify your email address'))
    html = (
        f"<p>{_l('Hi')} {name},</p>"
        f"<p><a href='{url}'>{_l('Click here to verify your email')}</a></p>"
        f"<p>{_l('This link expires in 24 hours. If you did not sign up, you can safely ignore this.')}</p>"
    )
    _send(
        to=to,
        subject=subject,
        html=html
    )


@bus.on("auth.send_reset_email")
def send_reset_email(to: str, name: str, url: str, **_):
    subject = str(_l('Reset your password'))
    html = (
        f"<p>{_l('Hi')} {name},</p>"
        f"<p><a href='{url}'>{_l('Click here to reset your password')}</a></p>"
        f"<p>{_l('This link expires in 30 minutes. If you did not request this, you can safely ignore this.')}</p>"
    )

    _send(
        to=to,
        subject=subject,
        html=html
    )


def _send(to: str, subject: str, html: str) -> None:
    try:
        msg = Message(subject=subject, recipients=[to], html=html)
        mail.send(msg)
        logger.info("[mailer] Sent '%s' → %s", subject, to)
    except Exception:
        logger.exception("[mailer] Failed to send '%s' → %s", subject, to)