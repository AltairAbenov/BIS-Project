"""
Tests: the manager adds products from the website, wholesale prices and VAT
(owner: Shointay Aigerim, week 14).
Each test runs the real website on a fresh temporary database (shop.db is not changed).
Run from the project folder:  python tests/test_manager_products.py
"""
import atexit
import io
import os
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from shop import create_app  # noqa: E402
from shop.catalog.pricing import tiers, unit_price, vat_included  # noqa: E402
from shop.manager.products import UPLOAD_DIR  # noqa: E402

results = []
MANAGER = ("manager@onlineshop.kz", "Manager123")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64        # the first bytes of a real PNG file
created_files = []


def check(test_id, name, ok, actual):
    results.append((test_id, name, "PASS" if ok else "FAIL", actual))


def new_site():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.remove(path)
    atexit.register(lambda: os.path.exists(path) and os.remove(path))
    app = create_app(database=path)
    app.config["TESTING"] = True
    return app, path


def client(app, email, password):
    c = app.test_client()
    c.post("/login", data={"email": email, "password": password})
    return c


def one(path, query, *args):
    con = sqlite3.connect(path)
    row = con.execute(query, args).fetchone()
    con.close()
    return row[0] if row else None


def product_form(**changes):
    data = {"name": "Office Chair Pro", "category": "Accessories", "new_category": "", "brand": "Ergo",
            "price": "85000", "stock_qty": "12", "description": "Chair with lumbar support.",
            "description_ru": "Кресло с поддержкой поясницы.",
            "feature_name": ["Warranty", "Colour", ""], "feature_value": ["24 months", "Black", ""]}
    data.update(changes)
    return data


atexit.register(lambda: [os.remove(f) for f in created_files if os.path.exists(f)])

# ---------- access ----------
app, db = new_site()
m = client(app, *MANAGER)
page = m.get("/manager/products").data.decode()
check("MP1", "Manager opens the product list", "Add product" in page and "Ryzen 5 7600" in page,
      f"{one(db, 'SELECT COUNT(*) FROM Products')} products listed")

guest = app.test_client().get("/manager/products/new")
courier = client(app, "courier@onlineshop.kz", "Courier123").post("/manager/products/new", data=product_form())
check("MP2", "Guest and courier cannot add products", guest.status_code == 302 and courier.status_code == 403
      and one(db, "SELECT COUNT(*) FROM Products WHERE name = 'Office Chair Pro'") == 0, "login page / 403")

# ---------- add a product ----------
data = product_form()
data["photo"] = (io.BytesIO(PNG), "../../evil name.png")
r = m.post("/manager/products/new", data=data, content_type="multipart/form-data")
pid = one(db, "SELECT product_id FROM Products WHERE name = 'Office Chair Pro'")
image = one(db, "SELECT image FROM Products WHERE product_id = ?", pid) or ""
created_files.append(os.path.join(UPLOAD_DIR, os.path.basename(image)))
check("MP3", "Add a product with 2 features and a photo", r.status_code == 302 and pid is not None
      and one(db, "SELECT COUNT(*) FROM Product_Features WHERE product_id = ?", pid) == 2
      and one(db, "SELECT added_by FROM Products WHERE product_id = ?", pid) == 2
      and image.startswith("uploads/") and "evil" not in image and os.path.exists(created_files[-1]),
      f"product #{pid}, photo saved as {image}")

page = app.test_client().get("/?q=office+chair").data.decode()
check("MP4", "The product is on the site at once", "Office Chair Pro" in page and image in page,
      "found by search, photo shown")

r = m.post("/manager/products/new", data=product_form(name="office chair PRO"))
check("MP5", "Same name in other letter case", r.status_code == 400 and b"already exists" in r.data
      and one(db, "SELECT COUNT(*) FROM Products WHERE name LIKE 'office chair pro'") == 1,
      "rejected by UNIQUE COLLATE NOCASE (week 12)")

r = m.post("/manager/products/new", data=product_form(name="Desk Lamp",
           feature_name=["Colour", "colour"], feature_value=["White", "Black"]))
check("MP6", "The same feature twice", r.status_code == 400 and b"written twice" in r.data
      and one(db, "SELECT COUNT(*) FROM Products WHERE name = 'Desk Lamp'") == 0, "nothing saved")

data = product_form(name="Desk Lamp")
data["photo"] = (io.BytesIO(b"<?php echo 'hack'; ?>"), "lamp.jpg")
r = m.post("/manager/products/new", data=data, content_type="multipart/form-data")
check("MP7", "A text file called .jpg", r.status_code == 400 and b"Only JPG, PNG or WEBP" in r.data
      and one(db, "SELECT COUNT(*) FROM Products WHERE name = 'Desk Lamp'") == 0, "rejected by the first bytes")

r = m.post("/manager/products/new", data=product_form(name="Desk Lamp", price="0", stock_qty="-3"))
check("MP8", "Price 0 and stock -3", r.status_code == 400 and b"bigger than 0" in r.data and b"0 or more" in r.data,
      "both fields marked")

# ---------- a new PC part works in the PC builder ----------
r = m.post("/manager/products/new", data=product_form(
    name="Core Ultra 5 245K", category="Processors", brand="Intel", price="159000", stock_qty="5",
    feature_name=["Socket", "TDP", "Integrated graphics"], feature_value=["LGA1851", "125 W", "Yes"]))
c = app.test_client()
c.post("/builder/preset/gaming")          # AM5 board in the build
page = c.get("/builder/cpu").data.decode()
part = page.split("Core Ultra 5 245K")[1].split("option__side")[0]
check("MP9", "New processor in the PC builder", r.status_code == 302 and "LGA1851 does not fit" in part,
      "listed, and the builder explains the socket problem")

# ---------- edit and stock ----------
r = m.post(f"/manager/products/{pid}/edit", data=product_form(price="79000", feature_name=["Warranty"], feature_value=["36 months"]))
check("MP10", "Edit: new price, features replaced", r.status_code == 302
      and one(db, "SELECT price FROM Products WHERE product_id = ?", pid) == 79000
      and one(db, "SELECT COUNT(*) FROM Product_Features WHERE product_id = ?", pid) == 1
      and one(db, "SELECT image FROM Products WHERE product_id = ?", pid) == image, "photo kept")

m.post(f"/manager/products/{pid}/stock", data={"stock_qty": "40"})
bad = m.post(f"/manager/products/{pid}/stock", data={"stock_qty": "many"}, follow_redirects=True)
check("MP11", "Quick stock update", one(db, "SELECT stock_qty FROM Products WHERE product_id = ?", pid) == 40
      and b"whole number" in bad.data, "40 saved, 'many' rejected")

# ---------- wholesale prices and VAT ----------
check("MP12", "Wholesale rules (pure functions)",
      unit_price(12000, "Accessories", 9) == 12000 and unit_price(12000, "Accessories", 10) == 11400
      and unit_price(12000, "Accessories", 50) == 10800 and unit_price(59000, "Software", 100) == 59000
      and vat_included(112000) == 12000 and tiers(59000, "Services") == [],
      "-5 % from 10, -10 % from 50, licenses fixed, VAT 12/112")

cust = app.test_client()
cust.post("/register", data=dict(full_name="Bulk Buyer", email="bulk@example.com", phone="",
                                  address="Almaty, Abay 1", password="secret123", password2="secret123"))
cust.post("/order/1", data={"quantity": "10", "order_token": "bulk-1"})
oid = one(db, "SELECT MAX(order_id) FROM Orders")
check("MP13", "10 mice in one order", one(db, "SELECT unit_price FROM Order_Items WHERE order_id = ?", oid) == 11400
      and one(db, "SELECT total_amount FROM Orders WHERE order_id = ?", oid) == 114000,
      "11 400 ₸ per mouse, total 114 000 ₸ (the server calculates it)")

cust.post("/cart/add/1", data={"quantity": "12"})
page = cust.get("/cart").data.decode()
check("MP14", "Cart shows the discount and VAT", "wholesale −5%" in page and "136 800" in page and "14 657" in page,
      "12 × 11 400 = 136 800 ₸, VAT inside 14 657 ₸")

print(f"{'test':<6}{'case':<44}{'result':<8}details")
for r in results:
    print(f"{r[0]:<6}{r[1]:<44}{r[2]:<8}{r[3]}")
print(f"\n{sum(r[2] == 'PASS' for r in results)} of {len(results)} tests passed")
