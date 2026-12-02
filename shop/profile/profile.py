"""
Profile rules and the manager's shop summary (owner: Yeleussizova Zhannur, week 13).

- a staff member can change their own name and phone (same rules as registration)
- password change: the current password must be correct; the new one has
  8+ characters with a letter and a digit, typed twice, and differs from the old one
- email and role cannot be changed here (only the admin manages accounts)

Week 14 - upgrade:
- a profile for CUSTOMERS too (/account): name, phone, delivery address, password,
  company details (B2B) and their own numbers (orders, paid, last orders)
- a profile PHOTO for everybody: JPG / PNG / WEBP up to 1 MB, the type is checked by the
  first bytes of the file, the file gets a random name; the photo is also shown in the header
- every role sees its own numbers: manager - the shop, courier - deliveries, admin - accounts
"""
import os
import re
import sqlite3
import uuid
from datetime import date

from werkzeug.security import check_password_hash, generate_password_hash

from ..customer.routes import NAME_RE, normalize_phone


class ProfileError(Exception):
    """args[0] is {field: message}."""


def get_staff(db, staff_id):
    return db.execute(
        "SELECT staff_id, full_name, email, phone, role, created_at, avatar FROM Staff WHERE staff_id = ?",
        (staff_id,),
    ).fetchone()


def update_details(db, staff_id, full_name, phone):
    full_name = re.sub(r"\s+", " ", (full_name or "").strip())
    phone = (phone or "").strip()
    errors = {}
    if not (2 <= len(full_name) <= 100) or not NAME_RE.match(full_name):
        errors["full_name"] = "Letters only, for example Dana Manager."
    if phone:
        phone = normalize_phone(phone)
        if phone is None:
            errors["phone"] = "Kazakhstan number, e.g. +7 701 123 45 67."
    if errors:
        raise ProfileError(errors)
    db.execute("UPDATE Staff SET full_name = ?, phone = ? WHERE staff_id = ?", (full_name, phone or None, staff_id))
    db.commit()
    return full_name


def change_password(db, staff_id, current, new, repeat):
    change_password_in(db, "Staff", "staff_id", staff_id, current, new, repeat)


def change_password_in(db, table, id_column, row_id, current, new, repeat):
    """The same password rules for staff and customers (table / column are fixed names, never from the user)."""
    row = db.execute(f"SELECT password_hash FROM {table} WHERE {id_column} = ?", (row_id,)).fetchone()
    errors = {}
    if row is None or not check_password_hash(row[0], current or ""):
        errors["current"] = "The current password is wrong."
    elif len(new) < 8 or not re.search(r"[^\W\d_]", new) or not re.search(r"\d", new):
        errors["new"] = "8+ characters with a letter and a digit."
    elif new == current:
        errors["new"] = "The new password must be different from the current one."
    elif new != repeat:
        errors["repeat"] = "Passwords do not match."
    if errors:
        raise ProfileError(errors)
    db.execute(f"UPDATE {table} SET password_hash = ? WHERE {id_column} = ?", (generate_password_hash(new), row_id))
    db.commit()


def manager_summary(db, today=None):
    """Numbers a manager checks every day."""
    today = today or date.today()
    month = today.strftime("%Y-%m")
    s = db.execute(
        "SELECT "
        "  SUM(order_date = ?) AS orders_today, "
        "  SUM(substr(order_date, 1, 7) = ?) AS orders_month, "
        "  COALESCE(SUM(CASE WHEN substr(order_date, 1, 7) = ? AND payment_status = 'paid' THEN total_amount END), 0) AS revenue_month, "
        "  SUM(payment_status IN ('pending', 'failed')) AS unpaid "
        "FROM Orders",
        (today.isoformat(), month, month),
    ).fetchone()
    failed = db.execute("SELECT COUNT(*) FROM Payments WHERE status = 'failed'").fetchone()[0]
    top = db.execute(
        "SELECT p.name, SUM(oi.quantity) AS sold FROM Order_Items oi "
        "JOIN Orders o ON o.order_id = oi.order_id JOIN Products p ON p.product_id = oi.product_id "
        "WHERE o.payment_status = 'paid' AND substr(o.order_date, 1, 7) = ? "
        "GROUP BY p.product_id ORDER BY sold DESC, p.name LIMIT 1",
        (month,),
    ).fetchone()
    return {
        "orders_today": s["orders_today"] or 0, "orders_month": s["orders_month"] or 0,
        "revenue_month": s["revenue_month"], "unpaid": s["unpaid"] or 0,
        "failed_attempts": failed, "top_product": top["name"] if top else None,
        "top_sold": top["sold"] if top else 0, "month": today.strftime("%B %Y"),
    }


# ---------- week 14: profile photo ----------

AVATAR_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static", "img", "avatars")
MAX_AVATAR = 1024 * 1024
TABLES = {"staff": ("Staff", "staff_id"), "customer": ("Customers", "customer_id")}


def picture_type(head):
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def save_avatar(db, kind, row_id, file_storage):
    """Check the uploaded photo, save it with a random name, remove the old photo."""
    if file_storage is None or not file_storage.filename:
        raise ProfileError({"avatar": "Choose a picture first."})
    data = file_storage.read(MAX_AVATAR + 1)
    if len(data) > MAX_AVATAR:
        raise ProfileError({"avatar": "The photo is bigger than 1 MB."})
    ext = picture_type(data[:16])
    if ext is None:
        raise ProfileError({"avatar": "Only JPG, PNG or WEBP pictures are accepted."})
    os.makedirs(AVATAR_DIR, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(AVATAR_DIR, name), "wb") as f:
        f.write(data)
    remove_avatar(db, kind, row_id, commit=False)
    table, column = TABLES[kind]
    db.execute(f"UPDATE {table} SET avatar = ? WHERE {column} = ?", ("avatars/" + name, row_id))
    db.commit()
    return "avatars/" + name


def remove_avatar(db, kind, row_id, commit=True):
    table, column = TABLES[kind]
    old = db.execute(f"SELECT avatar FROM {table} WHERE {column} = ?", (row_id,)).fetchone()
    if old and old[0]:
        path = os.path.join(AVATAR_DIR, os.path.basename(old[0]))
        if os.path.exists(path):
            os.remove(path)
        db.execute(f"UPDATE {table} SET avatar = NULL WHERE {column} = ?", (row_id,))
    if commit:
        db.commit()


def avatar_of(db, role, user_id):
    if role == "customer":
        row = db.execute("SELECT avatar FROM Customers WHERE customer_id = ?", (user_id,)).fetchone()
    else:
        row = db.execute("SELECT avatar FROM Staff WHERE staff_id = ?", (user_id,)).fetchone()
    return row[0] if row else None


# ---------- week 14: numbers for every role ----------

def courier_summary(db, staff_id):
    row = db.execute(
        "SELECT SUM(status = 'delivered') AS delivered, SUM(status = 'on_the_way') AS on_the_way, "
        "       SUM(status = 'delivered' AND substr(delivered_at, 1, 7) = ?) AS month "
        "FROM Deliveries WHERE courier_id = ?", (date.today().strftime("%Y-%m"), staff_id)).fetchone()
    waiting = db.execute(
        "SELECT COUNT(*) FROM Orders o WHERE o.payment_status = 'paid' "
        "AND NOT EXISTS (SELECT 1 FROM Deliveries d WHERE d.order_id = o.order_id)").fetchone()[0]
    return {"delivered": row["delivered"] or 0, "on_the_way": row["on_the_way"] or 0,
            "month": row["month"] or 0, "waiting": waiting}


def admin_summary(db):
    roles = dict(db.execute("SELECT role, COUNT(*) FROM Staff WHERE is_active = 1 GROUP BY role").fetchall())
    disabled = db.execute("SELECT COUNT(*) FROM Staff WHERE is_active = 0").fetchone()[0]
    customers = db.execute("SELECT COUNT(*) FROM Customers").fetchone()[0]
    companies = db.execute("SELECT COUNT(*) FROM Companies").fetchone()[0]
    return {"managers": roles.get("manager", 0), "couriers": roles.get("courier", 0), "disabled": disabled,
            "customers": customers, "companies": companies}


# ---------- week 14: customer profile ----------

def get_customer(db, customer_id):
    return db.execute(
        "SELECT c.customer_id, c.full_name, c.email, c.phone, c.address, c.avatar, c.company_id, "
        "       co.name AS company_name, co.bin AS company_bin, co.legal_address AS company_address "
        "FROM Customers c LEFT JOIN Companies co ON co.company_id = c.company_id WHERE c.customer_id = ?",
        (customer_id,)).fetchone()


def customer_summary(db, customer_id):
    row = db.execute(
        "SELECT COUNT(*) AS orders, "
        "       COALESCE(SUM(CASE WHEN payment_status = 'paid' THEN total_amount END), 0) AS paid, "
        "       SUM(payment_status IN ('pending', 'failed')) AS unpaid "
        "FROM Orders WHERE customer_id = ?", (customer_id,)).fetchone()
    reviews = db.execute("SELECT COUNT(*) FROM Reviews WHERE customer_id = ?", (customer_id,)).fetchone()[0]
    last = db.execute(
        "SELECT order_id, order_date, payment_status, total_amount FROM Orders WHERE customer_id = ? "
        "ORDER BY order_id DESC LIMIT 3", (customer_id,)).fetchall()
    return {"orders": row["orders"], "paid": row["paid"], "unpaid": row["unpaid"] or 0, "reviews": reviews, "last": last}


def update_customer(db, customer_id, full_name, phone, address):
    full_name = re.sub(r"\s+", " ", (full_name or "").strip())
    phone, address = (phone or "").strip(), (address or "").strip()
    errors = {}
    if not (2 <= len(full_name) <= 100) or not NAME_RE.match(full_name):
        errors["full_name"] = "Letters only, for example Dana Manager."
    if phone:
        phone = normalize_phone(phone)
        if phone is None:
            errors["phone"] = "Kazakhstan number, e.g. +7 701 123 45 67."
    if len(address) < 5:
        errors["address"] = "Enter your delivery address (city, street, house)."
    if errors:
        raise ProfileError(errors)
    db.execute("UPDATE Customers SET full_name = ?, phone = ?, address = ? WHERE customer_id = ?",
               (full_name, phone or None, address, customer_id))
    db.commit()
    return full_name


def update_company(db, customer_id, name, bin_number, legal_address):
    """Change the company details, or connect a company to a private account (B2B)."""
    name, legal_address = re.sub(r"\s+", " ", (name or "").strip()), (legal_address or "").strip()
    bin_number = re.sub(r"\D", "", bin_number or "")
    me = get_customer(db, customer_id)
    errors = {}
    if not 2 <= len(name) <= 150:
        errors["company_name"] = "Enter the company name, for example Steppe Logistics LLP."
    if len(legal_address) < 5:
        errors["legal_address"] = "Enter the legal address of the company."
    if me["company_id"] is None and not re.fullmatch(r"\d{12}", bin_number):
        errors["bin"] = "BIN is exactly 12 digits."
    if errors:
        raise ProfileError(errors)
    try:
        if me["company_id"]:
            # the BIN of a registered company is not changed: it identifies the company in documents
            db.execute("UPDATE Companies SET name = ?, legal_address = ? WHERE company_id = ?",
                       (name, legal_address, me["company_id"]))
        else:
            company_id = db.execute("INSERT INTO Companies (name, bin, legal_address) VALUES (?, ?, ?)",
                                    (name, bin_number, legal_address)).lastrowid
            db.execute("UPDATE Customers SET company_id = ? WHERE customer_id = ?", (company_id, customer_id))
        db.commit()
    except sqlite3.IntegrityError as e:
        db.rollback()
        raise ProfileError({"bin": "A company with this BIN is already registered."}) from e
