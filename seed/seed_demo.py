"""
Demo data for the presentation (owner: Shointay Aigerim, End-term).

The tables and the basic catalog are created by schema/*.sql when the site starts.
This script adds a "living" shop on top: companies, customers who can log in,
about 30 orders of the last two months with payments, deliveries and reviews,
so the manager dashboard, the courier page and the documents have something to show.

    python seed/seed_demo.py            add the demo data to shop.db (once)
    python seed/seed_demo.py --reset    delete shop.db first and start from zero

All demo customers have the password  Demo2026x  (only for this study project).
The script uses the same rules as the website: wholesale prices from shop/catalog/pricing.py,
passwords only as scrypt hashes, one paid payment per order.
"""
import os
import random
import sqlite3
import sys
from datetime import date, datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from shop import create_app  # noqa: E402  (creates the database from schema/)
from shop.catalog.pricing import unit_price  # noqa: E402
from shop.security import hash_password  # noqa: E402

DB = os.path.join(ROOT, "shop.db")
PASSWORD = "Demo2026x"
MARK = "@demo.onlineshop.kz"

COMPANIES = [
    ("Alatau Media LLP", "190340056789", "Almaty, Dostyk Ave 5"),
    ("Caspian Agro LLP", "180540098765", "Atyrau, Satpayev St 12"),
    ("Nura Clinic LLP", "200640011223", "Astana, Kabanbay Batyr Ave 40"),
]
# (full name, email name, company index or None, address)
CUSTOMERS = [
    ("Dana Seitova", "dana", 0, "Almaty, Dostyk Ave 5, office 3"),
    ("Arman Nurlanov", "arman", 0, "Almaty, Dostyk Ave 5, office 3"),
    ("Aliya Tulegenova", "aliya", 1, "Atyrau, Satpayev St 12"),
    ("Timur Bekov", "timur", 2, "Astana, Kabanbay Batyr Ave 40"),
    ("Aruzhan Bekova", "aruzhan", None, "Almaty, Abay Ave 150, flat 21"),
    ("Daniyar Omarov", "daniyar", None, "Shymkent, Tauke Khan Ave 8"),
]
REVIEWS = [
    (5, "Arrived the next day, everything works."),
    (4, "Good value for the price."),
    (5, "Bought for the whole office, no problems."),
    (4, "Works well, the box was a little damaged."),
    (5, "Exactly as in the description."),
]


def main():
    if "--reset" in sys.argv and os.path.exists(DB):
        os.remove(DB)
    create_app(DB)                       # tables, catalog and staff from schema/
    con = sqlite3.connect(DB)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    if con.execute("SELECT COUNT(*) FROM Customers WHERE email LIKE ?", ("%" + MARK,)).fetchone()[0]:
        print("Demo data is already in shop.db. Use --reset to start again.")
        return
    rnd = random.Random(14)              # the same data on every computer
    company_ids = [con.execute("INSERT INTO Companies (name, bin, legal_address) VALUES (?, ?, ?)", c).lastrowid
                   for c in COMPANIES]
    pw = hash_password(PASSWORD)
    customers = []
    for name, login, comp, address in CUSTOMERS:
        cid = con.execute(
            "INSERT INTO Customers (full_name, email, phone, address, password_hash, company_id) VALUES (?, ?, ?, ?, ?, ?)",
            (name, login + MARK, f"+7 701 {rnd.randint(100, 999)} {rnd.randint(10, 99)} {rnd.randint(10, 99)}",
             address, pw, company_ids[comp] if comp is not None else None)).lastrowid
        customers.append((cid, comp is not None))

    products = con.execute("SELECT product_id, category, price, stock_qty FROM Products "
                           "WHERE stock_qty > 20 AND category NOT IN ('Services')").fetchall()
    courier = con.execute("SELECT staff_id FROM Staff WHERE role = 'courier' ORDER BY staff_id LIMIT 1").fetchone()[0]
    today = date.today()
    orders = 0
    for _ in range(30):
        cid, is_company = rnd.choice(customers)
        day = today - timedelta(days=rnd.randint(0, 60))
        lines = rnd.sample(products, rnd.randint(1, 3))
        items = []
        for p in lines:
            qty = rnd.choice([10, 12, 20]) if is_company and rnd.random() < .4 else rnd.randint(1, 3)
            qty = min(qty, p["stock_qty"] - 1)
            items.append((p, qty, unit_price(p["price"], p["category"], qty)))
        total = sum(q * u for _, q, u in items)
        status = rnd.choices(["paid", "pending", "failed", "cancelled"], [70, 12, 8, 10])[0]
        oid = con.execute("INSERT INTO Orders (customer_id, order_date, payment_status, total_amount) VALUES (?, ?, ?, ?)",
                          (cid, day.isoformat(), status, total)).lastrowid
        for p, q, u in items:
            con.execute("INSERT INTO Order_Items (order_id, product_id, quantity, unit_price) VALUES (?, ?, ?, ?)",
                        (oid, p["product_id"], q, u))
            if status != "cancelled":
                con.execute("UPDATE Products SET stock_qty = stock_qty - ? WHERE product_id = ?", (q, p["product_id"]))
        paid_at = datetime.combine(day, datetime.min.time()) + timedelta(hours=rnd.randint(9, 20), minutes=rnd.randint(0, 59))
        if status in ("paid", "failed") or (status == "cancelled" and rnd.random() < .5):
            if status == "failed" or rnd.random() < .25:      # a declined card first
                con.execute("INSERT INTO Payments (order_id, amount, method, status, paid_at) VALUES (?, ?, 'card', 'failed', ?)",
                            (oid, total, paid_at.strftime("%Y-%m-%d %H:%M")))
            if status == "paid":
                con.execute("INSERT INTO Payments (order_id, amount, method, status, paid_at) VALUES (?, ?, ?, 'paid', ?)",
                            (oid, total, rnd.choice(["card", "kaspi", "cash"]), (paid_at + timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M")))
        if status == "paid" and day < today - timedelta(days=2):
            taken = paid_at + timedelta(hours=20)
            done = rnd.random() < .85
            con.execute("INSERT INTO Deliveries (order_id, courier_id, status, taken_at, delivered_at) VALUES (?, ?, ?, ?, ?)",
                        (oid, courier, "delivered" if done else "on_the_way", taken.strftime("%Y-%m-%d %H:%M"),
                         (taken + timedelta(hours=4)).strftime("%Y-%m-%d %H:%M") if done else None))
            if done and rnd.random() < .6:
                rating, text = rnd.choice(REVIEWS)
                con.execute("INSERT OR IGNORE INTO Reviews (product_id, customer_id, rating, comment, created_at) "
                            "VALUES (?, ?, ?, ?, ?)", (items[0][0]["product_id"], cid, rating, text,
                                                       (taken + timedelta(days=2)).strftime("%Y-%m-%d %H:%M")))
        orders += 1
    con.commit()
    print(f"Added {len(COMPANIES)} companies, {len(CUSTOMERS)} customers, {orders} orders.")
    print(f"Log in as dana{MARK} (company) or aruzhan{MARK} (private person), password {PASSWORD}")


if __name__ == "__main__":
    main()
