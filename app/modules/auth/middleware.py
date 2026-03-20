"""
Auth module middleware — registered on the auth blueprint only.
"""
from flask import Blueprint, g, request
from flask_login import current_user
from flask_babel import gettext as _

def register(bp: Blueprint) -> None:

    @bp.before_request
    def _block_inactive():
        """
        Prevent active sessions from continuing if the account is deactivated
        or soft-deleted between requests.
        """
        if current_user.is_authenticated:
            if current_user.is_deleted or not current_user.is_active:
                from flask_login import logout_user
                from flask import flash, redirect, url_for
                logout_user()
                flash(_('Your account has been deactivated.'), "error")
                return redirect(url_for("auth.login"))
