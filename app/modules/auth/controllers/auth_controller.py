"""
Auth controller — HTTP layer only.
Validates form input, calls the service, redirects or renders.
No business logic here.
"""
from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user, login_required

from app.modules.auth import services as svc
from flask_babel import gettext as _

# ── Register ──────────────────────────────────────────────────────────────────

def register_form():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))
    return render_template("register.html")


def register_submit():
    email     = request.form.get("email", "").strip()
    password  = request.form.get("password", "")
    password2 = request.form.get("password2", "")
    first     = request.form.get("first_name", "").strip()
    last      = request.form.get("last_name", "").strip()

    if not email or not password:
        flash(_('Email and password are required.'), 'error')
        return render_template("register.html")

    if password != password2:
        flash(_('Passwords do not match.'), 'error')
        return render_template("register.html")

    try:
        svc.auth_service.register(
            email=email,
            password=password,
            first_name=first or None,
            last_name=last or None,
        )
        flash(_('Account created! Check your email to verify your address.'), 'success')
        return redirect(url_for("auth.login"))
    except ValueError as e:
        flash(str(e), "error")
        return render_template("register.html")


# ── Email verification ────────────────────────────────────────────────────────

def verify_email(token: str):
    try:
        svc.auth_service.verify_email(token)
        flash(_('Email verified! You can now log in.'), 'success')
    except ValueError as e:
        flash(str(e), "error")
    return redirect(url_for("auth.login"))


def resend_verification():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        svc.auth_service.resend_verification(email)   # always silent
        flash(_('If that address is registered, a new link has been sent.'), 'info')
        return redirect(url_for("auth.login"))
    return render_template("resend_verification.html")


# ── Login / logout ────────────────────────────────────────────────────────────

def login_form():
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))
    return render_template("login.html")


def login_submit():
    email       = request.form.get("email", "").strip()
    password    = request.form.get("password", "")
    remember_me = request.form.get("remember_me") == "on"

    if not email or not password:
        flash(_('Email and password are required.'), 'error')
        return render_template("login.html")

    try:
        user = svc.auth_service.login(email, password)
        login_user(user, remember=remember_me)          # sets session + remember-me cookie
        next_url = request.args.get("next") or url_for("auth.dashboard")
        return redirect(next_url)
    except ValueError as e:
        flash(str(e), "error")
        return render_template("login.html")


def logout():
    logout_user()
    flash(_('You have been logged out.'), 'info')
    return redirect(url_for("auth.login"))


# ── Password reset ────────────────────────────────────────────────────────────

def forgot_password_form():
    return render_template("forgot_password.html")


def forgot_password_submit():
    email = request.form.get("email", "").strip()
    svc.auth_service.request_password_reset(email)     # always silent
    flash(_('If that address is registered, a reset link has been sent.'), 'info')
    return redirect(url_for("auth.login"))


def reset_password_form(token: str):
    return render_template("reset_password.html", token=token)


def reset_password_submit(token: str):
    password  = request.form.get("password", "")
    password2 = request.form.get("password2", "")

    if password != password2:
        flash(_('Passwords do not match.'), 'error')
        return render_template("reset_password.html", token=token)

    try:
        svc.auth_service.reset_password(token, password)
        flash(_('Password updated. Please log in.'), 'success')
        return redirect(url_for("auth.login"))
    except ValueError as e:
        flash(str(e), "error")
        return render_template("reset_password.html", token=token)


# ── Dashboard (post-login landing) ────────────────────────────────────────────

@login_required
def dashboard():
    if current_user.is_admin:
        return redirect(url_for("admin.dashboard"))
    return render_template("auth_dashboard.html", user=current_user)
