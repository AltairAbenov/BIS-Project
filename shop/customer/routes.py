"""
Pages of the customer side (owner: Abenov Altair).
Week 14 (new front): new design, cart, comparison, PC builder, B2B registration.
"""
import json
import os
import re
import sqlite3

from flask import abort, flash, redirect, render_template, request, session, url_for
from .. import security
from ..auth import login_required, start_customer_session
from ..catalog.catalog import get_features, new_order_token
from ..catalog.pricing import tiers, vat_included
from ..courier.delivery import delivery_status
from ..db import get_db
from ..payments.payments import payment_history
from . import bp
from . import builder as pc
from . import cart as shop_cart
from .categories import DIGITAL, chips, features_for, grouped, hero_value, icon_for
from .orders import OrderError, get_order, get_product, list_orders, place_cart_order, place_order
from .reviews import ReviewError, add_review, product_reviews, rating_summary, review_status
from .search import SORTS, matched_feature, read_filters, search_products


@bp.app_context_processor
def shop_context():
    """Numbers in the header (cart, comparison) and helpers for the product pictures."""
    return {"cart_count": shop_cart.cart_count(), "compare_ids": shop_cart.compare_ids(),
            "icon_for": icon_for}


def safe_next(default):
    """Go back only to a page of this site ("/cart"), never to another website (rule in security.py)."""
    return security.safe_next(request.args.get("next") or request.form.get("next"), default)


def card_data(db, products):
    """Features for the product cards: chips under the name and the text on the picture."""
    feats = features_for(db, [p["product_id"] for p in products])
    return {pid: {"chips": chips(f), "hero": hero_value(next(p["category"] for p in products if p["product_id"] == pid), f)}
            for pid, f in feats.items()}


# ---------- main page: search, filter, sort (owner: Abenov Altair; logic in search.py) ----------

@bp.route("/")
def index():
    db = get_db()
    f = read_filters(request.args)
    products = search_products(db, f)
    hints = {}
    if f["q"]:
        for p in products:
            if not all(w.lower() in p["name"].lower() for w in f["q"].split()):
                hints[p["product_id"]] = matched_feature(db, p["product_id"], f["q"])
    counts = dict(db.execute("SELECT category, COUNT(*) FROM Products GROUP BY category").fetchall())
    categories = sorted(counts)
    filtered = bool(f["q"] or f["category"] or f["min_price"] is not None or f["max_price"] is not None or f["in_stock"])
    return render_template("customer/index.html", products=products, categories=categories,
                           groups=grouped(counts), total=sum(counts.values()),
                           f=f, sorts=SORTS, hints=hints, cards=card_data(db, products), filtered=filtered)


# ---------- product page: features, rating, reviews, order form ----------

def render_product(product_id, error=None, qty="1", status=200):
    db = get_db()
    product = get_product(db, product_id)
    if product is None:
        abort(404)
    customer_id = session.get("customer_id")
    address = None
    token = None
    if customer_id:
        address = db.execute("SELECT address FROM Customers WHERE customer_id = ?",
                             (customer_id,)).fetchone()["address"]
        token = new_order_token()  # one form = one order (see catalog.py)
    avg, count = rating_summary(db).get(product_id, (0, 0))
    features = get_features(db, product_id)
    similar = db.execute(
        "SELECT product_id, name, brand, category, price, stock_qty, image, 0 AS rating_avg, 0 AS rating_count "
        "FROM Products WHERE category = ? AND product_id != ? ORDER BY price LIMIT 4",
        (product["category"], product_id),
    ).fetchall()
    return render_template(
        "customer/product.html", product=product, features=features,
        hero=hero_value(product["category"], features), digital=product["category"] in DIGITAL,
        reviews=product_reviews(db, product_id), rating_avg=avg, rating_count=count,
        review_state=review_status(db, customer_id, product_id),
        address=address, token=token, qty=qty, error=error,
        similar=similar, cards=card_data(db, similar),
        tiers=tiers(product["price"], product["category"]),   # week 14: wholesale prices (Aigerim)
    ), status


@bp.route("/product/<int:product_id>")
def product_page(product_id):
    return render_product(product_id)


@bp.route("/order/<int:product_id>", methods=["GET", "POST"])
@login_required
def order(product_id):
    """"Buy now": one product, one order (weeks 11-12, unchanged)."""
    if request.method == "GET":
        return redirect(url_for(".product_page", product_id=product_id))
    qty = request.form.get("quantity", "1")
    try:
        order_id, duplicate = place_order(get_db(), session["customer_id"], product_id, qty,
                                          token=request.form.get("order_token"))
    except OrderError as e:
        return render_product(product_id, error=str(e), qty=qty)
    if duplicate:
        flash(f"This form was already sent, so no second order was created. Here is order #{order_id}.", "info")
    else:
        flash(f"Order #{order_id} is placed. You can pay for it now.", "success")
    return redirect(url_for(".order_detail", order_id=order_id))


@bp.route("/product/<int:product_id>/review", methods=["POST"])
@login_required
def review(product_id):
    try:
        add_review(get_db(), session["customer_id"], product_id,
                   request.form.get("rating"), request.form.get("comment"))
    except ReviewError as e:
        flash(str(e), "error")
    else:
        flash("Thank you! Your review is published.", "success")
    return redirect(url_for(".product_page", product_id=product_id) + "#reviews")


# ---------- cart (week 14) ----------

@bp.route("/cart")
def cart():
    db = get_db()
    lines, total = shop_cart.lines(db)
    token = new_order_token() if session.get("customer_id") else None
    company = None
    if session.get("customer_id"):
        company = db.execute(
            "SELECT co.name, co.bin FROM Customers c JOIN Companies co ON co.company_id = c.company_id "
            "WHERE c.customer_id = ?", (session["customer_id"],)).fetchone()
    return render_template("customer/cart.html", lines=lines, total=total, token=token, company=company,
                           vat=vat_included(total), full_price=sum(l["price"] * l["qty"] for l in lines),
                           has_problem=any(l["problem"] for l in lines), cards=card_data(db, lines))


@bp.route("/cart/add/<int:product_id>", methods=["POST"])
def cart_add(product_id):
    try:
        shop_cart.add(get_db(), product_id, request.form.get("quantity", "1"))
    except shop_cart.CartError as e:
        flash(str(e), "error")
    else:
        flash("Added to the cart.", "success")
    return redirect(safe_next(url_for(".cart")))


@bp.route("/cart/update", methods=["POST"])
def cart_update():
    for key, value in request.form.items():
        if key.startswith("qty_") and key[4:].isdigit():
            value = value.strip()
            shop_cart.set_qty(int(key[4:]), int(value) if value.isdigit() else 0)
    return redirect(url_for(".cart"))


@bp.route("/cart/remove/<int:product_id>", methods=["POST"])
def cart_remove(product_id):
    shop_cart.remove(product_id)
    return redirect(url_for(".cart"))


@bp.route("/checkout", methods=["GET", "POST"])
@login_required
def checkout():
    """The whole cart becomes ONE order (one transaction, see place_cart_order)."""
    if request.method == "GET":
        return redirect(url_for(".cart"))
    try:
        order_id, duplicate = place_cart_order(get_db(), session["customer_id"], session.get("cart", {}),
                                               token=request.form.get("order_token"))
    except OrderError as e:
        flash(str(e), "error")
        return redirect(url_for(".cart"))
    shop_cart.clear()
    if duplicate:
        flash(f"This form was already sent, so no second order was created. Here is order #{order_id}.", "info")
    else:
        flash(f"Order #{order_id} is placed. You can pay for it now.", "success")
    return redirect(url_for(".order_detail", order_id=order_id))


# ---------- comparison (week 14) ----------

@bp.route("/compare")
def compare():
    products, rows = shop_cart.compare_table(get_db(), shop_cart.compare_ids())
    cheapest = min((p["price"] for p in products), default=None)
    return render_template("customer/compare.html", products=products, rows=rows, cheapest=cheapest)


@bp.route("/compare/toggle/<int:product_id>", methods=["POST"])
def compare_toggle(product_id):
    if get_product(get_db(), product_id) is None:
        abort(404)
    try:
        added = shop_cart.toggle_compare(product_id)
    except shop_cart.CartError as e:
        flash(str(e), "error")
    else:
        flash("Added to the comparison." if added else "Removed from the comparison.", "info")
    return redirect(safe_next(url_for(".compare")))


@bp.route("/compare/clear", methods=["POST"])
def compare_clear():
    session.pop("compare", None)
    return redirect(url_for(".compare"))


# ---------- PC builder (week 14) ----------

def load_build(db):
    """session["build"] = {slot: product_id} -> {slot: product with specs}."""
    build = {}
    for slot, pid in session.get("build", {}).items():
        if slot not in pc.SLOTS:
            continue
        p = db.execute("SELECT product_id, name, brand, category, price, stock_qty, image FROM Products "
                       "WHERE product_id = ?", (pid,)).fetchone()
        if p is None or p["category"] != pc.SLOTS[slot][0]:
            continue
        build[slot] = {**dict(p), "specs": pc.specs(slot, get_features(db, p["product_id"]))}
    return build


def save_build(build_ids):
    session["build"] = build_ids
    session.modified = True


@bp.route("/builder")
def builder_page():
    db = get_db()
    build = load_build(db)
    verdict = pc.check(build)
    total = sum(p["price"] for p in build.values())
    assembly = db.execute("SELECT product_id, price FROM Products WHERE name = 'PC assembly and testing'").fetchone()
    return render_template("customer/builder.html", slots=pc.SLOTS, build=build, verdict=verdict,
                           total=total, presets=pc.PRESETS, assembly=assembly)


@bp.route("/builder/<slot>")
def builder_pick(slot):
    if slot not in pc.SLOTS:
        abort(404)
    db = get_db()
    build = load_build(db)
    rows = db.execute("SELECT product_id, name, brand, category, price, stock_qty, image FROM Products "
                      "WHERE category = ? ORDER BY price", (pc.SLOTS[slot][0],)).fetchall()
    options = []
    for r in rows:
        candidate = {**dict(r), "specs": pc.specs(slot, get_features(db, r["product_id"]))}
        options.append({**candidate, "problem": pc.option_problem(slot, candidate, build)})
    options.sort(key=lambda o: (o["problem"] is not None, o["stock_qty"] <= 0, o["price"]))
    return render_template("customer/builder_pick.html", slot=slot, slot_info=pc.SLOTS[slot], options=options,
                           current=build.get(slot), cards=card_data(db, rows))


@bp.route("/builder/<slot>", methods=["POST"])
def builder_choose(slot):
    if slot not in pc.SLOTS:
        abort(404)
    product = get_product(get_db(), request.form.get("product_id", type=int) or 0)
    if product is None or product["category"] != pc.SLOTS[slot][0]:
        flash("This product does not fit this slot.", "error")
        return redirect(url_for(".builder_page"))
    ids = dict(session.get("build", {}))
    ids[slot] = product["product_id"]
    save_build(ids)
    return redirect(url_for(".builder_page"))


@bp.route("/builder/<slot>/remove", methods=["POST"])
def builder_remove(slot):
    ids = dict(session.get("build", {}))
    ids.pop(slot, None)
    save_build(ids)
    return redirect(url_for(".builder_page"))


@bp.route("/builder/preset/<name>", methods=["POST"])
def builder_preset(name):
    if name not in pc.PRESETS:
        abort(404)
    db = get_db()
    ids = {}
    for slot, product_name in pc.PRESETS[name][1].items():
        row = db.execute("SELECT product_id FROM Products WHERE name = ?", (product_name,)).fetchone()
        if row:
            ids[slot] = row[0]
    save_build(ids)
    return redirect(url_for(".builder_page"))


@bp.route("/builder/clear", methods=["POST"])
def builder_clear():
    session.pop("build", None)
    return redirect(url_for(".builder_page"))


@bp.route("/builder/to-cart", methods=["POST"])
def builder_to_cart():
    """Every part of a correct build goes to the cart (+ assembly service if ticked)."""
    db = get_db()
    build = load_build(db)
    verdict = pc.check(build)
    if not verdict["can_order"]:
        flash("Fix the red problems and choose every required part first.", "error")
        return redirect(url_for(".builder_page"))
    try:
        for p in build.values():
            shop_cart.add(db, p["product_id"], "1")
        if request.form.get("assembly") == "1":
            service = db.execute("SELECT product_id FROM Products WHERE name = 'PC assembly and testing'").fetchone()
            if service:
                shop_cart.add(db, service[0], "1")
    except shop_cart.CartError as e:
        flash(str(e), "error")
        return redirect(url_for(".builder_page"))
    flash("The build is in the cart.", "success")
    return redirect(url_for(".cart"))


# ---------- registration and login (owner: Abenov Altair) ----------

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
NAME_RE = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$")  # letters of any alphabet, spaces, - and '
BIN_RE = re.compile(r"^\d{12}$")


def normalize_phone(raw):
    """'87011234567' or '+7 (701) 123-45-67' -> '+7 701 123 45 67'; None if it is not a KZ number."""
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 11 and digits[0] in "78":
        d = digits[1:]
        return f"+7 {d[:3]} {d[3:6]} {d[6:8]} {d[8:]}"
    return None


def validate(form):
    """Check the registration form before saving. Returns a dict {field: error message}."""
    errors = {}
    if not (2 <= len(form["full_name"]) <= 100) or not NAME_RE.match(form["full_name"]):
        errors["full_name"] = "Use letters only (Latin, Cyrillic or Kazakh), for example Aigerim Shointay."
    if not EMAIL_RE.match(form["email"]):
        errors["email"] = "Enter a valid email, for example name@example.com."
    if form["phone"]:
        phone = normalize_phone(form["phone"])
        if phone is None:
            errors["phone"] = "Enter a Kazakhstan number, for example +7 701 123 45 67."
        else:
            form["phone"] = phone
    if len(form["address"]) < 5:
        errors["address"] = "Enter your delivery address (city, street, house)."
    pw = form["password"]
    if len(pw) < 8 or not re.search(r"[^\W\d_]", pw) or not re.search(r"\d", pw):
        errors["password"] = "At least 8 characters, with at least one letter and one digit."
    elif security.password_problem(pw, form["email"]):          # week 14: Khassanov Ramazan
        errors["password"] = security.password_problem(pw, form["email"])
    elif pw != form["password2"]:
        errors["password2"] = "Passwords do not match."
    # week 14: buying for a company (B2B)
    if form["account_type"] == "company":
        if not (2 <= len(form["company_name"]) <= 150):
            errors["company_name"] = "Enter the company name, for example Steppe Logistics LLP."
        if not BIN_RE.match(form["bin"]):
            errors["bin"] = "BIN is exactly 12 digits."
        if len(form["legal_address"]) < 5:
            errors["legal_address"] = "Enter the legal address of the company."
    return errors


@bp.route("/register", methods=["GET", "POST"])
def register():
    fields = ["full_name", "email", "phone", "address", "password", "password2",
              "account_type", "company_name", "bin", "legal_address"]
    form = {f: request.form.get(f, "").strip() for f in fields}
    form["full_name"] = re.sub(r"\s+", " ", form["full_name"])
    form["bin"] = re.sub(r"\D", "", form["bin"])
    if form["account_type"] not in ("company", "person"):
        # a form without the switch (older pages, tests) registers a private person
        form["account_type"] = "person" if request.method == "POST" else "company"
    errors = {}

    if request.method == "POST":
        form["email"] = form["email"].lower()
        errors = validate(form)
        if not errors:
            db = get_db()
            try:
                company_id = None
                if form["account_type"] == "company":
                    company_id = db.execute(
                        "INSERT INTO Companies (name, bin, legal_address) VALUES (?, ?, ?)",
                        (form["company_name"], form["bin"], form["legal_address"])).lastrowid
                cur = db.execute(
                    "INSERT INTO Customers (full_name, email, phone, address, password_hash, company_id) "
                    "VALUES (?, ?, ?, ?, ?, ?)",
                    (form["full_name"], form["email"], form["phone"] or None,
                     form["address"], security.hash_password(form["password"]), company_id),
                )
                db.commit()   # the company and the customer are saved together or not at all
            except sqlite3.IntegrityError as e:
                db.rollback()
                # The database rules (UNIQUE / CHECK) are the last line of defence
                if "Companies.bin" in str(e):
                    errors["bin"] = "A company with this BIN is already registered."
                elif "UNIQUE" in str(e):
                    errors["email"] = "This email is already registered. Log in instead."
                else:
                    errors["email"] = "The data did not pass the database rules."
            else:
                start_customer_session(cur.lastrowid, form["full_name"])
                flash(f"Registration complete. Welcome, {form['full_name']}!", "success")
                return redirect(safe_next(url_for(".index")))

    form["password"] = form["password2"] = ""  # never send passwords back to the page
    return render_template("customer/register.html", form=form, errors=errors)


# ---------- orders ----------

@bp.route("/orders/<int:order_id>")
@login_required
def order_detail(order_id):
    db = get_db()
    order, items = get_order(db, order_id, session["customer_id"])
    if order is None:
        abort(404)  # the order does not exist or belongs to another customer
    return render_template("customer/order_detail.html", order=order, items=items,
                           payments=payment_history(db, order_id),
                           delivery=delivery_status(db, order_id))


@bp.route("/orders")
@login_required
def my_orders():
    return render_template("customer/my_orders.html", orders=list_orders(get_db(), session["customer_id"]))


# ---------- photo credits (week 14) ----------

@bp.route("/credits")
def credits():
    """Where every product photo comes from and under which license (CC BY / BY-SA need this)."""
    path = os.path.join(bp.root_path, "..", "static", "img", "products", "credits.json")
    with open(path, encoding="utf-8") as f:
        photos = json.load(f)
    names = dict(get_db().execute("SELECT image, name FROM Products WHERE image IS NOT NULL").fetchall())
    return render_template("customer/credits.html", photos=photos, names=names)


@bp.app_errorhandler(404)
def not_found(_e):
    """A page in the new design instead of the plain Flask "Not Found"."""
    return render_template("customer/404.html"), 404
