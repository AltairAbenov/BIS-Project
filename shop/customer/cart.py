"""
Shopping cart and comparison list (owner: Abenov Altair, week 14 - new front).

Both are kept in the session (a signed cookie), so a guest can collect products
before registering. Only product ids and quantities are stored there - names
and prices are always read again from the database, so nobody can change
a price by editing the cookie. The order itself is checked again on the server
(place_cart_order in orders.py).

    session["cart"]    = {"12": 2, "5": 1}      product_id -> quantity
    session["compare"] = [12, 5, 7]              up to 4 products
"""
from flask import session

from ..catalog.pricing import discount_percent, unit_price
from .orders import get_product

MAX_QTY = 999
MAX_COMPARE = 4


class CartError(Exception):
    """Raised when a product cannot be put into the cart; the message is shown on the page."""


def _cart():
    return dict(session.get("cart", {}))


def _save(cart):
    session["cart"] = cart
    session.modified = True


def cart_count():
    return sum(session.get("cart", {}).values())


def add(db, product_id, raw_qty="1"):
    """Put a product into the cart (or add more of it). Returns the new quantity."""
    product = get_product(db, product_id)
    if product is None:
        raise CartError("This product does not exist.")
    if product["stock_qty"] <= 0:
        raise CartError("This product is out of stock.")
    raw_qty = (raw_qty or "1").strip()
    if not raw_qty.isdigit() or int(raw_qty) < 1:
        raise CartError("Quantity must be a whole number, for example 1 or 2.")
    cart = _cart()
    qty = min(cart.get(str(product_id), 0) + int(raw_qty), product["stock_qty"], MAX_QTY)
    cart[str(product_id)] = qty
    _save(cart)
    return qty


def set_qty(product_id, qty):
    cart = _cart()
    if qty <= 0:
        cart.pop(str(product_id), None)
    else:
        cart[str(product_id)] = min(qty, MAX_QTY)
    _save(cart)


def remove(product_id):
    set_qty(product_id, 0)


def clear():
    session.pop("cart", None)


def lines(db):
    """The cart for the page: [{product..., qty, line_total, problem}], total.
    A product that was deleted disappears; a quantity bigger than the stock is shown as a problem."""
    result, total = [], 0
    for pid, qty in _cart().items():
        p = db.execute(
            "SELECT product_id, name, brand, category, price, stock_qty, image FROM Products WHERE product_id = ?",
            (int(pid),),
        ).fetchone()
        if p is None:
            continue
        problem = None
        if p["stock_qty"] <= 0:
            problem = "This product is out of stock."
        elif qty > p["stock_qty"]:
            problem = "Only {n} left in stock."
        unit = unit_price(p["price"], p["category"], qty)          # week 14: wholesale price (Aigerim)
        line = {**dict(p), "qty": qty, "unit": unit, "discount": discount_percent(p["category"], qty),
                "line_total": qty * unit, "problem": problem}
        result.append(line)
        total += line["line_total"]
    return result, total


# ---------- comparison ----------

def compare_ids():
    return list(session.get("compare", []))


def toggle_compare(product_id):
    """Add the product to the comparison or take it out. Returns True if it is in the list now."""
    ids = compare_ids()
    if product_id in ids:
        ids.remove(product_id)
        added = False
    else:
        if len(ids) >= MAX_COMPARE:
            raise CartError("You can compare up to 4 products. Remove one first.")
        ids.append(product_id)
        added = True
    session["compare"] = ids
    return added


def compare_table(db, ids):
    """Products side by side: (products, rows). rows = [(feature, [value or None per product])]."""
    if not ids:
        return [], []
    marks = ",".join("?" * len(ids))
    found = {r["product_id"]: r for r in db.execute(
        f"SELECT p.product_id, p.name, p.brand, p.category, p.price, p.stock_qty, p.image, "
        f"  COALESCE((SELECT ROUND(AVG(rating), 1) FROM Reviews r WHERE r.product_id = p.product_id), 0) AS rating_avg "
        f"FROM Products p WHERE p.product_id IN ({marks})", ids)}
    products = [found[i] for i in ids if i in found]
    names, values = [], {}
    for row in db.execute(
        f"SELECT product_id, feature_name, feature_value FROM Product_Features "
        f"WHERE product_id IN ({marks}) ORDER BY feature_id", ids,
    ):
        if row[1] not in names:
            names.append(row[1])
        values[(row[0], row[1])] = row[2]
    rows = [(n, [values.get((p["product_id"], n)) for p in products]) for n in names]
    return products, rows
