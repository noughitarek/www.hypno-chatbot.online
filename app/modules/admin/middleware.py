from flask import Blueprint, flash, redirect, url_for, request
from flask_login import current_user
from app.core.registry import registry
from flask_babel import gettext as _

def _get_access_config() -> dict:
    module = registry.get("admin")
    if not module:
        return {}
    return module.meta.get("access", {})


def register(bp: Blueprint) -> None:

    @bp.before_request
    def _require_admin():
        if not current_user.is_authenticated:
            flash(_('Please log in to access this page.'), "error")
            return redirect(url_for("auth.login"))

        # ── Role type gate — not affected by role name changes ─────────────────
        if not current_user.is_admin:
            flash(_('You do not have permission to access this page.'), "error")
            return redirect(url_for("auth.dashboard"))

        # ── Permission gate ────────────────────────────────────────────────────
        access = _get_access_config()
        required_permission = access.get("required_permission")
        if required_permission and not current_user.has_permission(required_permission):
            flash(_('You do not have permission to access this page.'), "error")
            return redirect(url_for("auth.dashboard"))

        # ── Per-section permission gates ───────────────────────────────────────
        endpoint = request.endpoint or ""

        if endpoint.startswith("admin.role") and not current_user.has_permission("roles:manage"):
            flash(_('You need the \'roles:manage\' permission.'), "error")
            return redirect(url_for("admin.dashboard"))

        if endpoint == "admin.logs" and not current_user.has_permission("logs:read"):
            flash(_('You need the \'logs:read\' permission.'), "error")
            return redirect(url_for("admin.dashboard"))