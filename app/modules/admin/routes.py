from flask import Blueprint
from app.modules.admin import middleware
from app.modules.admin.controllers import dashboard_controller as dash
from app.modules.admin.controllers import users_controller as users
from app.modules.admin.controllers import roles_controller as roles
from app.modules.admin.controllers import logs_controller as logs

bp = Blueprint("admin", __name__, url_prefix="/admin", template_folder="templates")

middleware.register(bp)

# ── Dashboard ─────────────────────────────────────────────────────────────────
bp.add_url_rule("/",                              "dashboard",          dash.dashboard,         methods=["GET"])

# ── Users ─────────────────────────────────────────────────────────────────────
bp.add_url_rule("/users",                         "users",              users.index,             methods=["GET"])
bp.add_url_rule("/users/<user_id>",               "user_detail",        users.detail,            methods=["GET"])
bp.add_url_rule("/users/<user_id>/edit",          "user_edit",          users.edit,              methods=["GET"])
bp.add_url_rule("/users/<user_id>/edit",          "user_update",        users.update,            methods=["POST"])
bp.add_url_rule("/users/<user_id>/delete",        "user_delete",        users.delete,            methods=["POST"])
bp.add_url_rule("/users/<user_id>/restore",       "user_restore",       users.restore,           methods=["POST"])

# ── Roles & permissions ───────────────────────────────────────────────────────
bp.add_url_rule("/roles",                         "roles",              roles.index,             methods=["GET"])
bp.add_url_rule("/roles/new",                     "role_new",           roles.new,               methods=["GET"])
bp.add_url_rule("/roles/new",                     "role_create",        roles.create,            methods=["POST"])
bp.add_url_rule("/roles/<role_id>",               "role_detail",        roles.detail,            methods=["GET"])
bp.add_url_rule("/roles/<role_id>/edit",          "role_edit",          roles.edit,              methods=["GET"])
bp.add_url_rule("/roles/<role_id>/edit",          "role_update",        roles.update,            methods=["POST"])
bp.add_url_rule("/roles/<role_id>/delete",        "role_delete",        roles.delete,            methods=["POST"])

# ── Logs ──────────────────────────────────────────────────────────────────────
bp.add_url_rule("/logs",                          "logs",               logs.index,              methods=["GET"])

# ── Settings ──────────────────────────────────────────────────────────────────
bp.add_url_rule("/settings",                      "settings",           dash.coming_soon,        methods=["GET"])