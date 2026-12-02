"""
Tests for the new front of week 14: cart, comparison, PC builder, B2B registration,
language switch (owner: Abenov Altair, week 14 - new front / constructor).
Each test runs the real website on a fresh temporary database (shop.db is not changed).
Run from the project folder:  python tests/test_new_front.py
"""
import atexit
import os
import re
import sqlite3
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from shop import create_app  # noqa: E402
from shop.customer import builder as pc  # noqa: E402

results = []


def check(test_id, name, ok, actual):
    results.append((test_id, name, "PASS" if ok else "FAIL", actual))


def new_site():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.remove(path)
    atexit.register(lambda: os.path.exists(path) and os.remove(path))
    app = create_app(database=path)
    app.config["TESTING"] = True
    return app.test_client(), path


def one(path, query, *args):
    con = sqlite3.connect(path)
    row = con.execute(query, args).fetchone()
    con.close()
    return row[0] if row else None


def pid(path, name):
    return one(path, "SELECT product_id FROM Products WHERE name = ?", name)


def register(c, email, **extra):
    data = dict(full_name="Test Buyer", email=email, phone="", address="Almaty, Abay ave 10",
                password="secret123", password2="secret123")
    data.update(extra)
    return c.post("/register", data=data)


# ---------- catalog and photos ----------
c, db = new_site()
page = c.get("/").data.decode()
cards = re.findall(r"<h3>(.*?)</h3>", page)
check("F1", "Catalog with the new products", len(cards) == one(db, "SELECT COUNT(*) FROM Products") > 5
      and "/static/img/products/" in page, f"{len(cards)} product cards, photos shown")

page = c.get(f"/product/{pid(db, 'Ryzen 5 7600')}").data.decode()
check("F2", "Product page: features and description", "AM5" in page and "Socket" in page and "Popular AM5" in page,
      "socket AM5 from Product_Features, English description")

# ---------- cart: many products -> ONE order ----------
c, db = new_site()
register(c, "cart@example.com")
mouse, ssd = pid(db, "Wireless Mouse"), pid(db, "External SSD 1TB")
c.post(f"/cart/add/{mouse}", data={"quantity": "2"})
c.post(f"/cart/add/{ssd}", data={"quantity": "1"})
cart = c.get("/cart").data.decode()
token = re.search(r'name="order_token" value="([^"]+)"', cart).group(1)
r = c.post("/checkout", data={"order_token": token})
oid = one(db, "SELECT MAX(order_id) FROM Orders")
check("F3", "Cart with 2 products becomes one order",
      one(db, "SELECT COUNT(*) FROM Order_Items WHERE order_id = ?", oid) == 2
      and one(db, "SELECT total_amount FROM Orders WHERE order_id = ?", oid) == 2 * 12000 + 45000
      and one(db, "SELECT stock_qty FROM Products WHERE product_id = ?", mouse) == 38,
      f"order #{oid}: 2 lines, 69 000 ₸, mouse stock 40 -> 38")

c.post("/checkout", data={"order_token": token})
check("F4", "Same checkout form sent twice", one(db, "SELECT MAX(order_id) FROM Orders") == oid,
      "no second order (order_token, week 12 rule)")

monitor = pid(db, '27" Monitor')
c.post(f"/cart/add/{monitor}", data={"quantity": "1"})
c.post(f"/cart/add/{mouse}", data={"quantity": "1"})
c.post("/cart/update", data={f"qty_{monitor}": "9", f"qty_{mouse}": "1"})      # only 5 monitors in stock
cart = c.get("/cart").data.decode()
token = re.search(r'name="order_token" value="([^"]+)"', cart).group(1)
r = c.post("/checkout", data={"order_token": token}, follow_redirects=True).data.decode()
check("F5", "Too many monitors: nothing is saved", "Only 5 left" in r
      and one(db, "SELECT MAX(order_id) FROM Orders") == oid
      and one(db, "SELECT stock_qty FROM Products WHERE product_id = ?", mouse) == 38,
      "whole order rejected, mouse stock not touched")

# ---------- guest cart survives log in ----------
c, db = new_site()
c.post(f"/cart/add/{pid(db, 'USB-C Adapter')}")
register(c, "guest@example.com")
check("F6", "Guest cart is kept after registration", "USB-C Adapter" in c.get("/cart").data.decode(),
      "the product is still in the cart")

# ---------- comparison ----------
c, db = new_site()
ids = [pid(db, n) for n in ("Core i3-14100", "Ryzen 5 7600", "Ryzen 7 7800X3D", "Ryzen 9 7950X", "Core i7-14700K")]
for i in ids[:4]:
    c.post(f"/compare/toggle/{i}")
r = c.post(f"/compare/toggle/{ids[4]}", follow_redirects=True).data.decode()
page = c.get("/compare").data.decode()
check("F7", "Compare up to 4 products", "up to 4 products" in r and "Socket" in page and "LGA1700" in page and "AM5" in page,
      "5th product rejected, features side by side")

# ---------- PC builder (pure function) ----------
def part(slot, name):
    con = sqlite3.connect(db)
    rows = con.execute("SELECT f.feature_name, f.feature_value FROM Product_Features f JOIN Products p "
                       "ON p.product_id = f.product_id WHERE p.name = ?", (name,)).fetchall()
    con.close()
    return {"name": name, "specs": pc.specs(slot, rows)}

bad = pc.check({"cpu": part("cpu", "Core i5-14400F"), "motherboard": part("motherboard", "B650 Tomahawk WiFi")})
texts = [i["text"] for i in bad["issues"] if i["level"] == "error"]
check("F8", "Intel processor on an AM5 board", not bad["ok"] and any("socket" in t for t in texts)
      and any("no integrated graphics" in t for t in texts), "2 errors: socket, no graphics")

big = pc.check({"gpu": part("gpu", "GeForce RTX 4080 Super Suprim"), "case": part("case", "MasterBox Q300L"),
                "cpu": part("cpu", "Ryzen 7 7800X3D"), "psu": part("psu", "CV550 550 W Bronze")})
gpu_error = any(i["level"] == "error" and "gpu" in i["slots"] for i in big["issues"])
psu_warning = any(i["level"] == "warning" and i["slots"] == ["psu"] for i in big["issues"])
check("F9", "Long graphics card, weak power supply", not big["ok"] and gpu_error and psu_warning
      and big["watts"] == 320 + 120 + 75 and big["recommended_psu"] == 700,
      f"338 mm card in a 290 mm case: error; 550 W for ~{big['watts']} W: warning, 700 W recommended")

# ---------- PC builder pages ----------
c, db = new_site()
c.post("/builder/preset/gaming")
page = c.get("/builder").data.decode()
c.post("/builder/to-cart", data={"assembly": "1"})
cart = c.get("/cart").data.decode()
check("F10", "Ready build -> cart", "Everything is compatible" in page and cart.count("citem__info") == 8,
      "7 parts + assembly service in the cart")

c.post(f"/builder/cpu", data={"product_id": pid(db, "Core i5-14400F")})
page = c.get("/builder").data.decode()
r = c.post("/builder/to-cart", follow_redirects=True).data.decode()
check("F11", "Incompatible build cannot go to the cart", "slot--error" in page and "Fix the red problems" in r,
      "Intel CPU on AM5 board: red, button refused")

# ---------- B2B registration ----------
c, db = new_site()
r = register(c, "it@steppe.kz", account_type="company", company_name="Alatau Media LLP",
             bin="12345", legal_address="Almaty, Dostyk 5")
check("F12", "Company with a wrong BIN", r.status_code == 200 and b"exactly 12 digits" in r.data
      and one(db, "SELECT COUNT(*) FROM Customers WHERE email = 'it@steppe.kz'") == 0, "rejected")

r = register(c, "it@steppe.kz", account_type="company", company_name="Alatau Media LLP",
             bin="210240012345", legal_address="Almaty, Dostyk 5")       # BIN of the demo company
check("F13", "BIN that is already registered", b"already registered" in r.data
      and one(db, "SELECT COUNT(*) FROM Customers WHERE email = 'it@steppe.kz'") == 0,
      "rejected by UNIQUE, customer not saved either (one transaction)")

r = register(c, "it@alatau.kz", account_type="company", company_name="Alatau Media LLP",
             bin="190340056789", legal_address="Almaty, Dostyk 5")
check("F14", "Register a company", r.status_code == 302 and one(
      db, "SELECT co.bin FROM Customers c JOIN Companies co ON co.company_id = c.company_id "
          "WHERE c.email = 'it@alatau.kz'") == "190340056789", "customer linked to the company")

# ---------- language switch ----------
c, db = new_site()
r = c.get("/lang/ru", headers={"Referer": "http://localhost/cart"})
page = c.get("/").data.decode()
check("F15", "Switch to Russian", r.headers["Location"].endswith("/cart") and "Каталог" in page and "Войти" in page
      and "Процессоры" in page, "header, menu and categories in Russian")

register(c, "ru@example.com")
c.post(f"/order/{pid(db, 'Wireless Mouse')}", data={"quantity": "1", "order_token": "ru-1"})
page = c.get(f"/orders/{one(db, 'SELECT MAX(order_id) FROM Orders')}").data.decode()
check("F16", "Message from Python is translated", "оформлен. Его можно оплатить" in page,
      "“Order #8 is placed...” shown in Russian, the code is not changed")

r = c.get("/lang/xx", headers={"Referer": "https://evil.example.com/"})
check("F17", "Unknown language and foreign page", r.headers["Location"] == "/" and "lang=xx" not in r.headers.get("Set-Cookie", ""),
      "no redirect to another site, language not changed")

print(f"{'test':<6}{'case':<44}{'result':<8}details")
for r in results:
    print(f"{r[0]:<6}{r[1]:<44}{r[2]:<8}{r[3]}")
print(f"\n{sum(r[2] == 'PASS' for r in results)} of {len(results)} tests passed")
