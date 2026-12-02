"""
Admin part of the site (owner: Bakyt Aiganym, week 13).
Week 14: reset a staff password, delete an account, the person with a temporary
password must choose their own one before using the site.
"""
from flask import Blueprint, redirect, request, session, url_for

from ..nav import add_link

bp = Blueprint("admin", __name__, url_prefix="/admin")

add_link("Staff accounts", "admin.staff_list", roles=("admin",))

# pages that stay open while the person must choose a new password
FREE_ENDPOINTS = {"admin.new_password", "auth.logout", "auth.login", "static", "i18n.switch"}


@bp.before_app_request
def temporary_password_first():
    """Week 14: after a password reset the staff member can only open the "new password" page."""
    if session.get("role") not in ("manager", "courier", "admin") or request.endpoint in FREE_ENDPOINTS:
        return None
    from ..db import get_db   # imported here: the database is ready only inside a request
    row = get_db().execute("SELECT must_change_password FROM Staff WHERE staff_id = ?",
                           (session.get("staff_id"),)).fetchone()
    if row and row[0]:
        return redirect(url_for("admin.new_password"))
    return None

from . import routes  # noqa: E402,F401
