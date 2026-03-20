"""
Auth routes — wires URLs to controller functions.
Blueprint is named 'auth'; all URLs are prefixed /auth/.
"""
from flask import Blueprint
from app.modules.auth import middleware
from app.modules.auth.controllers import auth_controller as ctrl

bp = Blueprint("auth", __name__, url_prefix="/auth", template_folder="templates")

middleware.register(bp)

# ── Register ──────────────────────────────────────────────────────────────────
bp.add_url_rule("/register",            "register",            ctrl.register_form,   methods=["GET"])
bp.add_url_rule("/register",            "register_submit",     ctrl.register_submit, methods=["POST"])

# ── Email verification ────────────────────────────────────────────────────────
bp.add_url_rule("/verify/<token>",      "verify_email",        ctrl.verify_email,    methods=["GET"])
bp.add_url_rule("/resend-verification", "resend_verification", ctrl.resend_verification, methods=["GET", "POST"])

# ── Login / logout ────────────────────────────────────────────────────────────
bp.add_url_rule("/login",               "login",               ctrl.login_form,      methods=["GET"])
bp.add_url_rule("/login",               "login_submit",        ctrl.login_submit,    methods=["POST"])
bp.add_url_rule("/logout",              "logout",              ctrl.logout,          methods=["POST"])

# ── Password reset ────────────────────────────────────────────────────────────
bp.add_url_rule("/forgot-password",              "forgot_password",       ctrl.forgot_password_form,   methods=["GET"])
bp.add_url_rule("/forgot-password",              "forgot_password_submit",ctrl.forgot_password_submit, methods=["POST"])
bp.add_url_rule("/reset-password/<token>",       "reset_password_form",   ctrl.reset_password_form,    methods=["GET"])
bp.add_url_rule("/reset-password/<token>",       "reset_password_submit", ctrl.reset_password_submit,  methods=["POST"])

# ── Dashboard ─────────────────────────────────────────────────────────────────
bp.add_url_rule("/dashboard",           "dashboard",           ctrl.dashboard,       methods=["GET"])
