"""
Profile pages (owner: Yeleussizova Zhannur, week 13).
Week 14: /account for customers, profile photo for everybody, numbers for every role.
"""
from flask import flash, redirect, render_template, request, session, url_for

from ..auth import login_required, role_required
from ..db import get_db
from . import bp
from .profile import (ProfileError, admin_summary, change_password, change_password_in, courier_summary,
                      customer_summary, get_customer, get_staff, manager_summary, remove_avatar, save_avatar,
                      update_company, update_customer, update_details)

STAFF = ("manager", "courier", "admin")


# ---------- staff: /manager/profile/ (week 13) ----------

def render_profile(details_errors=None, password_errors=None, form=None, status=200, avatar_errors=None):
    db = get_db()
    me = get_staff(db, session["staff_id"])
    summary = manager_summary(db) if me["role"] == "manager" else None
    deliveries = courier_summary(db, me["staff_id"]) if me["role"] == "courier" else None
    accounts = admin_summary(db) if me["role"] == "admin" else None
    return render_template(
        "profile/profile.html", me=me, summary=summary, deliveries=deliveries, accounts=accounts, form=form or {},
        details_errors=details_errors or {}, password_errors=password_errors or {}, avatar_errors=avatar_errors or {},
    ), status


@bp.route("/manager/profile/")
@role_required(*STAFF)
def view():
    return render_profile()


@bp.route("/manager/profile/details", methods=["POST"])
@role_required(*STAFF)
def details():
    try:
        name = update_details(get_db(), session["staff_id"], request.form.get("full_name"), request.form.get("phone"))
    except ProfileError as e:
        return render_profile(details_errors=e.args[0], form=request.form, status=400)
    session["name"] = name
    flash("Your details are saved.", "success")
    return redirect(url_for(".view"))


@bp.route("/manager/profile/password", methods=["POST"])
@role_required(*STAFF)
def password():
    try:
        change_password(get_db(), session["staff_id"], request.form.get("current", ""),
                        request.form.get("new", ""), request.form.get("repeat", ""))
    except ProfileError as e:
        return render_profile(password_errors=e.args[0], status=400)
    flash("Your password is changed. Use the new password next time you log in.", "success")
    return redirect(url_for(".view"))


@bp.route("/manager/profile/avatar", methods=["POST"])
@role_required(*STAFF)
def avatar():
    db = get_db()
    if request.form.get("remove") == "1":
        remove_avatar(db, "staff", session["staff_id"])
        flash("The photo is removed.", "info")
        return redirect(url_for(".view"))
    try:
        save_avatar(db, "staff", session["staff_id"], request.files.get("avatar"))
    except ProfileError as e:
        return render_profile(avatar_errors=e.args[0], status=400)
    flash("Your photo is saved.", "success")
    return redirect(url_for(".view"))


# ---------- week 14: customers: /account ----------

def render_account(errors=None, form=None, status=200):
    db = get_db()
    me = get_customer(db, session["customer_id"])
    return render_template("profile/account.html", me=me, stats=customer_summary(db, me["customer_id"]),
                           errors=errors or {}, form=form or {}), status


@bp.route("/account")
@login_required
def account():
    return render_account()


@bp.route("/account/details", methods=["POST"])
@login_required
def account_details():
    try:
        name = update_customer(get_db(), session["customer_id"], request.form.get("full_name"),
                               request.form.get("phone"), request.form.get("address"))
    except ProfileError as e:
        return render_account(e.args[0], request.form, 400)
    session["name"] = name
    flash("Your details are saved.", "success")
    return redirect(url_for(".account"))


@bp.route("/account/company", methods=["POST"])
@login_required
def account_company():
    try:
        update_company(get_db(), session["customer_id"], request.form.get("company_name"),
                       request.form.get("bin"), request.form.get("legal_address"))
    except ProfileError as e:
        return render_account(e.args[0], request.form, 400)
    flash("The company details are saved.", "success")
    return redirect(url_for(".account"))


@bp.route("/account/password", methods=["POST"])
@login_required
def account_password():
    try:
        change_password_in(get_db(), "Customers", "customer_id", session["customer_id"], request.form.get("current", ""),
                           request.form.get("new", ""), request.form.get("repeat", ""))
    except ProfileError as e:
        return render_account(e.args[0], status=400)
    flash("Your password is changed. Use the new password next time you log in.", "success")
    return redirect(url_for(".account"))


@bp.route("/account/avatar", methods=["POST"])
@login_required
def account_avatar():
    db = get_db()
    if request.form.get("remove") == "1":
        remove_avatar(db, "customer", session["customer_id"])
        flash("The photo is removed.", "info")
        return redirect(url_for(".account"))
    try:
        save_avatar(db, "customer", session["customer_id"], request.files.get("avatar"))
    except ProfileError as e:
        return render_account(e.args[0], status=400)
    flash("Your photo is saved.", "success")
    return redirect(url_for(".account"))
