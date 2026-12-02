"""
Products added by the manager from the website (owner: Shointay Aigerim, week 14).

Task from the table: "the manager adds a product directly from the site by herself".

- name: 2-100 characters and UNIQUE (the week 12 rule COLLATE NOCASE in the database)
- category: one of the existing categories or a new one (2-50 characters)
- price > 0 and stock >= 0 - whole numbers, CHECK rules in the database too
- up to 10 features "name: value"; the same name twice is rejected
  (UNIQUE (product_id, feature_name) from week 12)
- photo: JPG, PNG or WEBP up to 2 MB. The file type is checked by its first bytes,
  not by the name, and the file gets a new random name - the name from the user
  is never used on the server.
- the product and all its features are saved in ONE transaction:
  if one feature is wrong, nothing is saved.
- Products.added_by / added_at remember which manager added the product and when.
"""
import os
import re
import sqlite3
import uuid
from datetime import datetime

MAX_FEATURES = 10
MAX_PHOTO = 2 * 1024 * 1024
UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "static", "img", "products", "uploads")
# first bytes of the allowed picture formats
SIGNATURES = {b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png"}


class ProductError(Exception):
    """Raised when the product cannot be saved. args[0] = {field: message}."""


def photo_type(head):
    for signature, ext in SIGNATURES.items():
        if head.startswith(signature):
            return ext
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def save_photo(file_storage):
    """Check and save the uploaded photo. Returns the file name for Products.image (or None)."""
    if file_storage is None or not file_storage.filename:
        return None
    data = file_storage.read(MAX_PHOTO + 1)
    if len(data) > MAX_PHOTO:
        raise ProductError({"photo": "The photo is bigger than 2 MB."})
    ext = photo_type(data[:16])
    if ext is None:
        raise ProductError({"photo": "Only JPG, PNG or WEBP pictures are accepted."})
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    name = f"{uuid.uuid4().hex}.{ext}"
    with open(os.path.join(UPLOAD_DIR, name), "wb") as f:
        f.write(data)
    return "uploads/" + name


def read_form(form):
    """The product form -> (clean values, features, errors)."""
    v = {k: (form.get(k) or "").strip() for k in
         ("name", "category", "new_category", "brand", "price", "stock_qty", "description", "description_ru")}
    v["name"] = re.sub(r"\s+", " ", v["name"])
    if v["category"] == "_new":
        v["category"] = re.sub(r"\s+", " ", v["new_category"])
    errors = {}
    if not 2 <= len(v["name"]) <= 100:
        errors["name"] = "The name must have 2 to 100 characters."
    if not 2 <= len(v["category"]) <= 50:
        errors["category"] = "Choose a category or type a new one."
    if len(v["brand"]) > 50:
        errors["brand"] = "The brand can have at most 50 characters."
    price = v["price"].replace(" ", "")
    if not price.isdigit() or int(price) <= 0:
        errors["price"] = "The price is a whole number of tenge, bigger than 0."
    stock = v["stock_qty"].replace(" ", "")
    if not stock.isdigit():
        errors["stock_qty"] = "The stock is a whole number, 0 or more."
    for key in ("description", "description_ru"):
        if len(v[key]) > 300:
            errors[key] = "The description can have at most 300 characters."

    features, seen = [], set()
    names, values = form.getlist("feature_name"), form.getlist("feature_value")
    for fname, fvalue in zip(names, values):
        fname, fvalue = fname.strip(), fvalue.strip()
        if not fname and not fvalue:
            continue
        if not fname or not fvalue:
            errors["features"] = "Every feature needs a name and a value."
        elif fname.lower() in seen:
            errors["features"] = f"The feature '{fname}' is written twice."
        else:
            seen.add(fname.lower())
            features.append((fname[:50], fvalue[:100]))
    if len(features) > MAX_FEATURES:
        errors["features"] = f"At most {MAX_FEATURES} features."
    if not errors:
        v["price"], v["stock_qty"] = int(price), int(stock)
    return v, features, errors


def _write_features(db, product_id, features):
    db.execute("DELETE FROM Product_Features WHERE product_id = ?", (product_id,))
    for fname, fvalue in features:
        db.execute("INSERT INTO Product_Features (product_id, feature_name, feature_value) VALUES (?, ?, ?)",
                   (product_id, fname, fvalue))


def _integrity(e):
    if "Products.name" in str(e):
        return {"name": "A product with this name already exists."}
    if "UNIQUE" in str(e):
        return {"features": "A feature name is used twice."}
    return {"name": "The product breaks a database rule."}


def create_product(db, values, features, image, staff_id):
    """INSERT the product and its features in one transaction. Returns the new product_id."""
    try:
        cur = db.execute(
            "INSERT INTO Products (name, category, price, stock_qty, brand, image, description, description_ru, "
            "added_by, added_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (values["name"], values["category"], values["price"], values["stock_qty"], values["brand"] or None,
             image, values["description"] or None, values["description_ru"] or None,
             staff_id, datetime.now().strftime("%Y-%m-%d %H:%M")),
        )
        _write_features(db, cur.lastrowid, features)
        db.commit()
    except sqlite3.IntegrityError as e:
        db.rollback()
        raise ProductError(_integrity(e)) from e
    return cur.lastrowid


def update_product(db, product_id, values, features, image):
    """UPDATE the product; the features are replaced by the ones from the form. One transaction."""
    try:
        db.execute(
            "UPDATE Products SET name = ?, category = ?, price = ?, stock_qty = ?, brand = ?, "
            "description = ?, description_ru = ?, image = COALESCE(?, image) WHERE product_id = ?",
            (values["name"], values["category"], values["price"], values["stock_qty"], values["brand"] or None,
             values["description"] or None, values["description_ru"] or None, image, product_id),
        )
        _write_features(db, product_id, features)
        db.commit()
    except sqlite3.IntegrityError as e:
        db.rollback()
        raise ProductError(_integrity(e)) from e


def set_stock(db, product_id, raw):
    """Quick change of the stock from the product list (delivery from the supplier)."""
    raw = (raw or "").strip()
    if not raw.isdigit():
        raise ProductError({"_": "The stock is a whole number, 0 or more."})
    cur = db.execute("UPDATE Products SET stock_qty = ? WHERE product_id = ?", (int(raw), product_id))
    db.commit()
    if cur.rowcount != 1:
        raise ProductError({"_": "This product does not exist."})


def list_products(db, q="", category=""):
    sql = ("SELECT p.product_id, p.name, p.brand, p.category, p.price, p.stock_qty, p.image, p.added_at, "
           "       s.full_name AS added_by_name, "
           "       (SELECT COUNT(*) FROM Product_Features f WHERE f.product_id = p.product_id) AS features "
           "FROM Products p LEFT JOIN Staff s ON s.staff_id = p.added_by WHERE 1 = 1 ")
    params = []
    if q:
        sql += "AND (p.name LIKE ? OR p.brand LIKE ?) "
        params += [f"%{q}%", f"%{q}%"]
    if category:
        sql += "AND p.category = ? "
        params.append(category)
    sql += "ORDER BY p.added_at IS NULL, p.added_at DESC, p.category, p.name"
    return db.execute(sql, params).fetchall()
