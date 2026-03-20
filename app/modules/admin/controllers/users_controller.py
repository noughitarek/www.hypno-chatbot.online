"""
Users controller — full CRUD inside the admin panel.
"""
from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user

from app.modules.auth.models.user import User
from app.modules.auth.models.role import Role
from app.extensions import db
from flask_babel import gettext as _

def index():
    page         = request.args.get("page", 1, type=int)
    per_page     = request.args.get("per_page", 20, type=int)
    search       = request.args.get("q", "").strip()
    show_deleted = request.args.get("deleted") == "1"

    query = db.session.query(User)
    query = query.filter(User.is_deleted == show_deleted)  # noqa: E712

    if search:
        like = f"%{search}%"
        query = query.filter(
            User.email.ilike(like) |
            User.first_name.ilike(like) |
            User.last_name.ilike(like)
        )

    pagination = query.order_by(User.created_at.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return render_template(
        "users/index.html",
        users=pagination.items,
        pagination=pagination,
        search=search,
        show_deleted=show_deleted,
    )


def detail(user_id: str):
    user = User.get_or_404(user_id)
    return render_template("users/detail.html", user=user)


def edit(user_id: str):
    user  = User.get_or_404(user_id)
    roles = Role.query.filter_by(is_deleted=False).all()
    return render_template("users/edit.html", user=user, roles=roles)


def update(user_id: str):
    user = User.get_or_404(user_id)

    user.first_name  = request.form.get("first_name",  "").strip() or None
    user.last_name   = request.form.get("last_name",   "").strip() or None
    user.is_active   = request.form.get("is_active")   == "1"
    user.is_verified = request.form.get("is_verified") == "1"

    role_ids = request.form.getlist("roles")
    user.roles = Role.query.filter(Role.id.in_(role_ids)).all() if role_ids else []

    db.session.commit()
    flash(_('%(name)s updated successfully.', name=user.full_name), 'success')
    return redirect(url_for("admin.user_detail", user_id=user_id))


def delete(user_id: str):
    user = User.get_or_404(user_id)

    if str(user.id) == str(current_user.id):
        flash(_('You cannot deactivate your own account.'), "error")
        return redirect(url_for("admin.users"))

    user.soft_delete(actor=str(current_user.id))
    db.session.commit()
    flash(_('%(email)s has been deactivated.', email=user.email), 'success')
    return redirect(url_for("admin.users"))


def restore(user_id: str):
    user = db.session.query(User).filter_by(id=user_id).first()
    if not user:
        flash(_('User not found.'), "error")
        return redirect(url_for("admin.users"))

    user.restore()
    db.session.commit()
    flash(_('%(email)s has been restored.', email=user.email), 'success')
    return redirect(url_for("admin.users"))