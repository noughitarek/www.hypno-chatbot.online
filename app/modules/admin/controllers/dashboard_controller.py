"""
Dashboard controller — stats overview + placeholder handler for future sections.
"""
from flask import render_template, request
from app.modules.auth.models.user import User
from app.modules.auth.models.role import Role
from app.extensions import db
from flask_babel import gettext as _

def dashboard():
    total_users    = db.session.query(User).filter_by(is_deleted=False).count()
    active_users   = db.session.query(User).filter_by(is_deleted=False, is_active=True).count()
    verified_users = db.session.query(User).filter_by(is_deleted=False, is_verified=True).count()
    deleted_users  = db.session.query(User).filter_by(is_deleted=True).count()
    total_roles    = db.session.query(Role).filter_by(is_deleted=False).count()

    # Latest 5 registrations for the dashboard feed
    recent_users = (
        db.session.query(User)
        .filter_by(is_deleted=False)
        .order_by(User.created_at.desc())
        .limit(5)
        .all()
    )

    stats = [
        {"label": _("Total users"),    "value": total_users,    "icon": "👥", "color": "blue"},
        {"label": _("Active"),         "value": active_users,   "icon": "✅", "color": "green"},
        {"label": _("Verified"),       "value": verified_users, "icon": "📧", "color": "teal"},
        {"label": _("Deactivated"),    "value": deleted_users,  "icon": "🚫", "color": "red"},
        {"label": _("Roles"),          "value": total_roles,    "icon": "🔑", "color": "purple"},
    ]

    return render_template(
        "admin_dashboard.html",
        stats=stats,
        recent_users=recent_users,
    )


def coming_soon():
    section = request.path.strip("/").split("/")[-1].replace("-", " ").title()
    return render_template("_coming_soon.html", section=section)