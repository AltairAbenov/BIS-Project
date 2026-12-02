"""
Manager dashboard (owner: Shointay Aigerim, week 13 - manager account).
Week 14: product list, "Add product" and "Edit product" pages (rules in products.py).
Only staff with the role "manager" can open these pages.
"""
from flask import abort, flash, redirect, render_template, request, session, url_for

from ..auth import role_required
from ..catalog.catalog import get_features
from ..db import get_db
from . import bp
from .products import ProductError, create_product, list_products, read_form, save_photo, set_stock, update_product

STATUSES = ("pending", "failed", "paid", "cancelled")
LOW_STOCK = 10


def shop_summary(db):
    """Numbers for the top of the dashboard."""
    row = db.execute(
        "SELECT COUNT(*) AS orders, "
        "  SUM(payment_status IN ('pending', 'failed')) AS unpaid, "
        "  COALESCE(SUM(CASE WHEN payment_status IN ('pending', 'failed') THEN total_amount END), 0) AS unpaid_sum, "
        "  COALESCE(SUM(CASE WHEN payment_status = 'paid' THEN total_amount END), 0) AS revenue, "
        "  SUM(payment_status = 'cancelled') AS cancelled "
        "FROM Orders"
    ).fetchone()
    return dict(row)


@bp.route("/")
@role_required("manager")
def dashboard():
    db = get_db()
    status = request.args.get("status", "")
    q = request.args.get("q", "").strip()

    sql = (
        "SELECT o.order_id, o.order_date, o.payment_status, o.total_amount, "
        "       c.full_name, c.email, "
        "       (SELECT COUNT(*) FROM Payments p WHERE p.order_id = o.order_id) AS attempts, "
        "       (SELECT COUNT(*) FROM Payments p WHERE p.order_id = o.order_id AND p.status = 'failed') AS failed, "
        "       (SELECT GROUP_CONCAT(pr.name || ' x' || oi.quantity, ', ') "
        "          FROM Order_Items oi JOIN Products pr ON pr.product_id = oi.product_id "
        "         WHERE oi.order_id = o.order_id) AS products "
        "FROM Orders o JOIN Customers c ON c.customer_id = o.customer_id WHERE 1 = 1 "
    )
    params = []
    if status == "unpaid":
        sql += "AND o.payment_status IN ('pending', 'failed') "
    elif status in STATUSES:
        sql += "AND o.payment_status = ? "
        params.append(status)
    if q:
        sql += "AND (c.full_name LIKE ? OR c.email LIKE ?) "
        params += [f"%{q}%", f"%{q}%"]
    sql += "ORDER BY o.order_id DESC"

    low_stock = db.execute(
        "SELECT product_id, name, stock_qty FROM Products WHERE stock_qty < ? ORDER BY stock_qty", (LOW_STOCK,)
    ).fetchall()
    return render_template(
        "manager/dashboard.html", orders=db.execute(sql, params).fetchall(),
        summary=shop_summary(db), low_stock=low_stock, status=status, q=q,
        statuses=STATUSES, low_limit=LOW_STOCK,
    )


@bp.route("/orders/<int:order_id>")
@role_required("manager")
def order_view(order_id):
    """The manager can open any order (customers only their own)."""
    db = get_db()
    order = db.execute(
        "SELECT o.*, c.full_name, c.email, c.phone, c.address "
        "FROM Orders o JOIN Customers c ON c.customer_id = o.customer_id WHERE o.order_id = ?",
        (order_id,),
    ).fetchone()
    if order is None:
        abort(404)
    items = db.execute(
        "SELECT p.name, oi.quantity, oi.unit_price, oi.quantity * oi.unit_price AS line_total "
        "FROM Order_Items oi JOIN Products p ON p.product_id = oi.product_id WHERE oi.order_id = ?",
        (order_id,),
    ).fetchall()
    payments = db.execute(
        "SELECT method, status, amount, paid_at FROM Payments WHERE order_id = ? ORDER BY payment_id",
        (order_id,),
    ).fetchall()
    return render_template("manager/order.html", order=order, items=items, payments=payments)


# ---------- week 14: products added by the manager ----------

def categories(db):
    return [r[0] for r in db.execute("SELECT DISTINCT category FROM Products ORDER BY category")]


def feature_names(db):
    """Names already used in the catalog, as hints (the PC builder needs exactly these names)."""
    return [r[0] for r in db.execute(
        "SELECT feature_name FROM Product_Features GROUP BY feature_name ORDER BY COUNT(*) DESC LIMIT 40")]


@bp.route("/products")
@role_required("manager")
def products():
    db = get_db()
    q, category = request.args.get("q", "").strip(), request.args.get("category", "")
    return render_template("manager/products.html", products=list_products(db, q, category),
                           categories=categories(db), q=q, category=category, low_limit=LOW_STOCK)


def render_form(product=None, values=None, features=None, errors=None, status=200):
    db = get_db()
    return render_template("manager/product_form.html", product=product, values=values or {},
                           features=features or [], errors=errors or {}, categories=categories(db),
                           feature_names=feature_names(db)), status


@bp.route("/products/new", methods=["GET", "POST"])
@role_required("manager")
def product_new():
    if request.method == "GET":
        return render_form(values={"category": request.args.get("category", "")})
    db = get_db()
    values, features, errors = read_form(request.form)
    if errors:
        return render_form(values=values, features=features, errors=errors, status=400)
    try:
        image = save_photo(request.files.get("photo"))
        product_id = create_product(db, values, features, image, session["staff_id"])
    except ProductError as e:
        return render_form(values=values, features=features, errors=e.args[0], status=400)
    flash(f"Product “{values['name']}” is added to the catalog.", "success")
    return redirect(url_for("customer.product_page", product_id=product_id))


@bp.route("/products/<int:product_id>/edit", methods=["GET", "POST"])
@role_required("manager")
def product_edit(product_id):
    db = get_db()
    product = db.execute("SELECT * FROM Products WHERE product_id = ?", (product_id,)).fetchone()
    if product is None:
        abort(404)
    if request.method == "GET":
        return render_form(product, dict(product), [tuple(f) for f in get_features(db, product_id)])
    values, features, errors = read_form(request.form)
    if errors:
        return render_form(product, values, features, errors, status=400)
    try:
        image = save_photo(request.files.get("photo"))
        update_product(db, product_id, values, features, image)
    except ProductError as e:
        return render_form(product, values, features, e.args[0], status=400)
    flash(f"Product “{values['name']}” is saved.", "success")
    return redirect(url_for(".products"))


@bp.route("/products/<int:product_id>/stock", methods=["POST"])
@role_required("manager")
def product_stock(product_id):
    try:
        set_stock(get_db(), product_id, request.form.get("stock_qty"))
    except ProductError as e:
        flash(e.args[0]["_"], "error")
    else:
        flash("Stock is updated.", "success")
    return redirect(url_for(".products", q=request.args.get("q") or None))
