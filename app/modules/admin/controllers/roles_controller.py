"""
Roles & permissions controller.
Requires roles:manage permission — enforced in middleware.
"""
from flask import flash, redirect, render_template, request, url_for
from app.modules.auth.models.role import Permission, Role, RoleType
from app.extensions import db
import uuid
from flask_babel import gettext as _

def index():
    roles = Role.query.filter_by(is_deleted=False).order_by(Role.name).all()
    permissions = Permission.query.filter_by(is_deleted=False).order_by(Permission.name).all()
    return render_template("roles/index.html", roles=roles, permissions=permissions)


def new():
    permissions = Permission.query.filter_by(is_deleted=False).order_by(Permission.name).all()
    return render_template("roles/edit.html", role=None, permissions=permissions)


def create():
    name = request.form.get("name", "").strip().lower()
    description = request.form.get("description", "").strip() or None
    type_val = request.form.get("type", "user")
    role_type = RoleType[type_val] if type_val in RoleType.__members__ else RoleType.user
    perm_ids = request.form.getlist("permissions")

    if not name:
        flash(_('Role name is required.'), 'error')
        permissions = Permission.query.filter_by(is_deleted=False).all()
        return render_template("roles/edit.html", role=None, permissions=permissions)

    if Role.query.filter_by(name=name, is_deleted=False).first():
        flash(_('A role named \'%(name)s\' already exists.', name=name), "error")
        permissions = Permission.query.filter_by(is_deleted=False).all()
        return render_template("roles/edit.html", role=None, permissions=permissions)

    role = Role(name=name, description=description, type=role_type)
    if perm_ids:
        role.permissions = Permission.query.filter(
            Permission.id.in_([uuid.UUID(p) for p in perm_ids])
        ).all()

    db.session.add(role)
    db.session.commit()
    flash(_('Role \'%(name)s\' created.', name=role.name), "success")
    return redirect(url_for("admin.roles"))


def detail(role_id: str):
    role = Role.get_or_404(role_id)
    return render_template("roles/detail.html", role=role)


def edit(role_id: str):
    role = Role.get_or_404(role_id)
    permissions = Permission.query.filter_by(is_deleted=False).order_by(Permission.name).all()
    return render_template("roles/edit.html", role=role, permissions=permissions)


def update(role_id: str):
    role = Role.get_or_404(role_id)
    name        = request.form.get("name", "").strip().lower()
    description = request.form.get("description", "").strip() or None
    perm_ids    = request.form.getlist("permissions")

    if not name:
        flash(_('Role name is required.'), 'error')
        permissions = Permission.query.filter_by(is_deleted=False).all()
        return render_template("roles/edit.html", role=role, permissions=permissions)

    existing = Role.query.filter_by(name=name, is_deleted=False).first()
    if existing and str(existing.id) != role_id:
        flash(_('A role named \'%(name)s\' already exists.', name=name), "error")
        permissions = Permission.query.filter_by(is_deleted=False).all()
        return render_template("roles/edit.html", role=role, permissions=permissions)

    try:
        # Fetch permissions BEFORE touching the role
        new_permissions = (
            Permission.query.filter(
                Permission.id.in_([uuid.UUID(p) for p in perm_ids]),
                Permission.is_deleted == False,   # noqa: E712
            ).all()
            if perm_ids else []
        )

        # Now update the role — all in one transaction
        role.name        = name
        role.description = description
        type_val = request.form.get("type", "user")
        role.type = RoleType[type_val] if type_val in RoleType.__members__ else RoleType.user
        # Clear and re-assign to avoid stale association state
        role.permissions.clear()
        db.session.flush()   # flush the clear before adding new ones

        for perm in new_permissions:
            role.permissions.append(perm)

        db.session.commit()
        flash(_('Role \'%(name)s\' updated.', name=role.name), "success")

    except Exception:
        db.session.rollback()
        flash(_('An error occurred while updating the role. Please try again.'), "error")
        permissions = Permission.query.filter_by(is_deleted=False).all()
        return render_template("roles/edit.html", role=role, permissions=permissions)

    return redirect(url_for("admin.role_detail", role_id=role_id))


def delete(role_id: str):
    role = Role.get_or_404(role_id)

    if role.name in ("admin", "user"):
        flash(_('The \'%(name)s\' role is protected and cannot be deleted.', name=role.name), "error")
        return redirect(url_for("admin.roles"))

    role.soft_delete()
    db.session.commit()
    flash(_('Role \'%(name)s\' deleted.', name=role.name), "success")
    return redirect(url_for("admin.roles"))