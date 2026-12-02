"""
Staff account rules (owner: Bakyt Aiganym, week 13 - admin).

- the admin creates accounts for managers and couriers
  (new admin accounts are not created from the website)
- full name: letters only; email: valid and not used by any customer or staff member;
  temporary password: 8+ characters with a letter and a digit (stored only as a hash)
- the admin can disable and enable accounts; a disabled account cannot log in
  and loses access at once (see role_required in shop/auth.py)
- the admin cannot disable their own account (the shop must always have an admin)

Week 14 (task "reset a staff password / delete an account"):
- reset_password(): a new random temporary password (shown to the admin ONCE, stored only as
  a hash); the person must choose their own password right after logging in
- delete_staff(): an account without history is deleted from the database; an account with
  deliveries cannot be deleted (FOREIGN KEY ... RESTRICT keeps the history of orders), so it is
  anonymised: name and email are replaced, the password is destroyed, the account is switched off
- the admin cannot reset their own password here or delete their own account
- every action is written to Admin_Actions (who, what, with whom, when)
"""
import re
import secrets
import sqlite3
import string
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from ..customer.routes import EMAIL_RE, NAME_RE, normalize_phone

ROLES_ADMIN_CAN_CREATE = ("manager", "courier")


class AccountError(Exception):
    """Raised when the account cannot be created or changed; the message is shown on the page."""


def list_staff(db):
    return db.execute(
        "SELECT staff_id, full_name, email, phone, role, is_active, created_at, must_change_password, deleted_at "
        "FROM Staff ORDER BY deleted_at IS NOT NULL, is_active DESC, role, full_name"
    ).fetchall()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def log_action(db, admin_id, staff_id, staff_name, action):
    """One row in Admin_Actions. The caller commits (same transaction as the action)."""
    db.execute("INSERT INTO Admin_Actions (admin_id, staff_id, staff_name, action, done_at) VALUES (?, ?, ?, ?, ?)",
               (admin_id, staff_id, staff_name, action, now()))


def recent_actions(db, limit=8):
    return db.execute(
        "SELECT a.action, a.staff_name, a.done_at, s.full_name AS admin_name FROM Admin_Actions a "
        "JOIN Staff s ON s.staff_id = a.admin_id ORDER BY a.action_id DESC LIMIT ?", (limit,)).fetchall()


def temporary_password(length=12):
    """Random letters and digits, with at least one letter and one digit (the password rule)."""
    alphabet = string.ascii_letters + string.digits
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(length))
        if any(c.isalpha() for c in pw) and any(c.isdigit() for c in pw):
            return pw


def _other_staff(db, staff_id, admin_id, own_account_message):
    if staff_id == admin_id:
        raise AccountError({"_": own_account_message})
    row = db.execute("SELECT staff_id, full_name, role, deleted_at FROM Staff WHERE staff_id = ?", (staff_id,)).fetchone()
    if row is None or row["deleted_at"]:
        raise AccountError({"_": f"Account #{staff_id} does not exist."})
    return row


def reset_password(db, staff_id, admin_id):
    """Give a new temporary password. Returns (name, password) - the password is shown once."""
    row = _other_staff(db, staff_id, admin_id, "You cannot reset your own password here. Use My profile.")
    password = temporary_password()
    db.execute("UPDATE Staff SET password_hash = ?, must_change_password = 1 WHERE staff_id = ?",
               (generate_password_hash(password), staff_id))
    log_action(db, admin_id, staff_id, row["full_name"], "reset_password")
    db.commit()
    return row["full_name"], password


def delete_staff(db, staff_id, admin_id):
    """Delete the account, or anonymise it when it has history. Returns (name, "deleted" | "anonymised")."""
    row = _other_staff(db, staff_id, admin_id, "You cannot delete your own account.")
    if row["role"] == "admin" and db.execute(
            "SELECT COUNT(*) FROM Staff WHERE role = 'admin' AND is_active = 1 AND deleted_at IS NULL").fetchone()[0] <= 1:
        raise AccountError({"_": "The last admin cannot be deleted."})
    history = db.execute("SELECT COUNT(*) FROM Deliveries WHERE courier_id = ?", (staff_id,)).fetchone()[0]
    try:
        if history:
            db.execute(
                "UPDATE Staff SET full_name = ?, email = ?, phone = NULL, password_hash = ?, is_active = 0, "
                "must_change_password = 0, deleted_at = ? WHERE staff_id = ?",
                (f"Deleted account {staff_id}", f"deleted-{staff_id}@deleted.invalid",
                 generate_password_hash(secrets.token_hex(32)), now(), staff_id))
            result = "anonymised"
        else:
            db.execute("UPDATE Products SET added_by = NULL WHERE added_by = ?", (staff_id,))
            db.execute("DELETE FROM Staff WHERE staff_id = ?", (staff_id,))
            result = "deleted"
        log_action(db, admin_id, staff_id, row["full_name"], "anonymise" if history else "delete")
        db.commit()
    except sqlite3.IntegrityError as e:
        db.rollback()
        raise AccountError({"_": f"The account cannot be deleted: {e}"}) from e
    return row["full_name"], result


def check_new_password(current_hash, new, repeat):
    """Rules for the password the person chooses after a reset. Returns {field: error}."""
    errors = {}
    if len(new) < 8 or not re.search(r"[^\W\d_]", new) or not re.search(r"\d", new):
        errors["new"] = "8+ characters with a letter and a digit."
    elif check_password_hash(current_hash, new):
        errors["new"] = "Choose your own password, not the temporary one."
    elif new != repeat:
        errors["repeat"] = "Passwords do not match."
    return errors


def check_form(form):
    """Returns {field: error}. Cleans the values in the form dict."""
    errors = {}
    form["full_name"] = re.sub(r"\s+", " ", form.get("full_name", "").strip())
    form["email"] = form.get("email", "").strip().lower()
    form["phone"] = form.get("phone", "").strip()
    if not (2 <= len(form["full_name"]) <= 100) or not NAME_RE.match(form["full_name"]):
        errors["full_name"] = "Letters only, for example Dana Manager."
    if not EMAIL_RE.match(form["email"]):
        errors["email"] = "Enter a valid email."
    if form["phone"]:
        phone = normalize_phone(form["phone"])
        if phone is None:
            errors["phone"] = "Kazakhstan number, e.g. +7 701 123 45 67."
        else:
            form["phone"] = phone
    if form.get("role") not in ROLES_ADMIN_CAN_CREATE:
        errors["role"] = "Choose manager or courier."
    pw = form.get("password", "")
    if len(pw) < 8 or not re.search(r"[^\W\d_]", pw) or not re.search(r"\d", pw):
        errors["password"] = "8+ characters with a letter and a digit."
    return errors


def create_staff(db, form):
    """Create a manager or courier account. Returns the new staff_id."""
    errors = check_form(form)
    if errors:
        raise AccountError(errors)
    try:
        cur = db.execute(
            "INSERT INTO Staff (full_name, email, phone, role, password_hash, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (form["full_name"], form["email"], form["phone"] or None, form["role"],
             generate_password_hash(form["password"]), datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        db.commit()
    except sqlite3.IntegrityError as e:
        db.rollback()
        if "UNIQUE" in str(e):
            raise AccountError({"email": "This email is already used by a customer or a staff account."}) from e
        raise AccountError({"email": f"The account breaks a database rule: {e}"}) from e
    return cur.lastrowid


def set_active(db, staff_id, active, admin_id):
    """Disable (active=False) or enable an account."""
    if staff_id == admin_id and not active:
        raise AccountError({"_": "You cannot disable your own account."})
    row = db.execute("SELECT full_name, deleted_at FROM Staff WHERE staff_id = ?", (staff_id,)).fetchone()
    if row is None or row["deleted_at"]:
        raise AccountError({"_": f"Account #{staff_id} does not exist."})
    db.execute("UPDATE Staff SET is_active = ? WHERE staff_id = ?", (1 if active else 0, staff_id))
    log_action(db, admin_id, staff_id, row[0], "enable" if active else "disable")   # week 14
    db.commit()
    return row[0]


def staff_counts(db):
    return {r[0]: r[1] for r in db.execute(
        "SELECT role, COUNT(*) FROM Staff WHERE is_active = 1 AND deleted_at IS NULL GROUP BY role")}
