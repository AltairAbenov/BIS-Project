"""
Admin pages (owner: Bakyt Aiganym, week 13).
Only staff with the role "admin" can open them.
Week 14: reset password, delete account, "choose your own password" page for any staff member.
"""
from flask import abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import generate_password_hash

from ..auth import home_url, role_required
from ..db import get_db
from . import bp
from .accounts import (ROLES_ADMIN_CAN_CREATE, AccountError, check_new_password, create_staff, delete_staff,
                       list_staff, recent_actions, reset_password, set_active, staff_counts)


def render_page(form=None, errors=None, status=200, new_password=None):
    db = get_db()
    return render_template(
        "admin/staff.html", staff=list_staff(db), counts=staff_counts(db),
        form=form or {"role": "courier"}, errors=errors or {}, roles=ROLES_ADMIN_CAN_CREATE,
        me=session.get("staff_id"), new_password=new_password, actions=recent_actions(db),
    ), status


@bp.route("/")
@role_required("admin")
def staff_list():
    return render_page()


@bp.route("/staff/new", methods=["POST"])
@role_required("admin")
def staff_new():
    form = {k: request.form.get(k, "") for k in ("full_name", "email", "phone", "role", "password")}
    try:
        create_staff(get_db(), form)
    except AccountError as e:
        form["password"] = ""
        return render_page(form, e.args[0], status=400)
    flash(f"Account for {form['full_name']} ({form['role']}) is created. Give them the temporary password.", "success")
    return redirect(url_for(".staff_list"))


@bp.route("/staff/<int:staff_id>/<action>", methods=["POST"])
@role_required("admin")
def staff_toggle(staff_id, action):
    if action not in ("disable", "enable"):
        return redirect(url_for(".staff_list"))
    try:
        name = set_active(get_db(), staff_id, action == "enable", session["staff_id"])
    except AccountError as e:
        flash(e.args[0]["_"], "error")
    else:
        flash(f"{name}: account {'enabled' if action == 'enable' else 'disabled'}.", "info")
    return redirect(url_for(".staff_list"))


# ---------- week 14: reset password, delete account ----------

@bp.route("/staff/<int:staff_id>/reset-password", methods=["POST"])
@role_required("admin")
def staff_reset(staff_id):
    try:
        name, password = reset_password(get_db(), staff_id, session["staff_id"])
    except AccountError as e:
        flash(e.args[0]["_"], "error")
        return redirect(url_for(".staff_list"))
    # the password is shown on this page only once and is not put into the cookie (flash) or the log
    return render_page(new_password={"name": name, "password": password})


@bp.route("/staff/<int:staff_id>/delete", methods=["POST"])
@role_required("admin")
def staff_delete(staff_id):
    try:
        name, result = delete_staff(get_db(), staff_id, session["staff_id"])
    except AccountError as e:
        flash(e.args[0]["_"], "error")
    else:
        if result == "deleted":
            flash(f"The account of {name} is deleted.", "info")
        else:
            flash(f"{name} has deliveries, so the account is anonymised and switched off instead of deleted.", "info")
    return redirect(url_for(".staff_list"))


@bp.route("/password/new", methods=["GET", "POST"])
def new_password():
    """Any staff member after a reset: choose your own password (the temporary one stops working)."""
    if session.get("role") not in ("manager", "courier", "admin"):
        abort(403)
    db = get_db()
    me = db.execute("SELECT staff_id, full_name, password_hash, must_change_password FROM Staff WHERE staff_id = ?",
                    (session.get("staff_id"),)).fetchone()
    if me is None:
        session.clear()
        return redirect(url_for("auth.login"))
    errors = {}
    if request.method == "POST":
        errors = check_new_password(me["password_hash"], request.form.get("new", ""), request.form.get("repeat", ""))
        if not errors:
            db.execute("UPDATE Staff SET password_hash = ?, must_change_password = 0 WHERE staff_id = ?",
                       (generate_password_hash(request.form["new"]), me["staff_id"]))
            db.commit()
            flash("Your new password is saved.", "success")
            return redirect(home_url(session["role"]))
    return render_template("admin/new_password.html", me=me, errors=errors), 400 if errors else 200
