"""
Tests: documents of an order - invoice, VAT invoice, waybill, act (owner: Khassanov Ramazan, week 14).
Each test runs the real website on a fresh temporary database (shop.db is not changed).
Run from the project folder:  python tests/test_documents.py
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
from shop.payments.documents import words_en, words_ru  # noqa: E402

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
    return app, path


def one(path, query, *args):
    con = sqlite3.connect(path)
    row = con.execute(query, args).fetchone()
    con.close()
    return row[0] if row else None


def pid(path, name):
    return one(path, "SELECT product_id FROM Products WHERE name = ?", name)


def login(app, email, password):
    c = app.test_client()
    c.post("/login", data={"email": email, "password": password})
    return c


app, db = new_site()

# a company buys a PC build with the assembly service
c = app.test_client()
c.post("/register", data=dict(account_type="company", company_name="Alatau Media LLP", bin="190340056789",
                              legal_address="Almaty, Dostyk 5", full_name="Dana Seitova", email="dana@alatau.kz",
                              phone="", address="Almaty, Dostyk 5, office 3", password="Steppe2026x", password2="Steppe2026x"))
c.post(f"/cart/add/{pid(db, 'Ryzen 5 7600')}")
c.post(f"/cart/add/{pid(db, 'PC assembly and testing')}")
token = re.search(r'name="order_token" value="([^"]+)"', c.get("/cart").data.decode()).group(1)
c.post("/checkout", data={"order_token": token})
oid = one(db, "SELECT MAX(order_id) FROM Orders")

page = c.get(f"/orders/{oid}/documents").data.decode()
check("D1", "Invoice for a new order", "Invoice for payment" in page and f"INV-{oid:06d}" in page
      and "Alatau Media LLP" in page and "190340056789" in page and "One hundred fourteen thousand tenge" in page,
      "company and BIN of the buyer, sum in words")

page = c.get(f"/orders/{oid}/documents?doc=vat").data.decode()
check("D2", "No VAT invoice before the payment", "Invoice for payment" in page and f"VAT-{oid:06d}" not in page,
      "the page falls back to the invoice")

c.post(f"/orders/{oid}/pay", data={"method": "card", "bank_answer": "approved"})
page = c.get(f"/orders/{oid}/documents?doc=vat").data.decode()
check("D3", "VAT invoice after the payment", f"VAT-{oid:06d}" in page and "88 393" in page and "10 607" in page
      and "12 214" in page, "processor 99 000 = 88 393 + VAT 10 607; VAT of the order 12 214 ₸")

waybill = c.get(f"/orders/{oid}/documents?doc=waybill").data.decode()
act = c.get(f"/orders/{oid}/documents?doc=act").data.decode()
check("D4", "Waybill = goods, act = services", "Ryzen 5 7600" in waybill.split("paper__table")[1] and
      "PC assembly" not in waybill.split("paper__table")[1] and "PC assembly" in act.split("paper__table")[1]
      and "Ryzen" not in act.split("paper__table")[1], "the processor on the waybill, the assembly on the act")

other = app.test_client()
other.post("/register", data=dict(full_name="Other Buyer", email="other@example.com", phone="", address="Almaty 12345",
                                  password="Steppe2026x", password2="Steppe2026x"))
check("D5", "Another customer opens the documents", other.get(f"/orders/{oid}/documents").status_code == 404,
      "404: customers see only their own orders")

manager = login(app, "manager@onlineshop.kz", "Manager123").get(f"/orders/{oid}/documents")
courier = login(app, "courier@onlineshop.kz", "Courier123").get(f"/orders/{oid}/documents")
guest = app.test_client().get(f"/orders/{oid}/documents")
check("D6", "Manager yes, courier no, guest -> log in", manager.status_code == 200 and courier.status_code == 403
      and guest.status_code == 302, f"{manager.status_code} / {courier.status_code} / {guest.status_code}")

c.set_cookie("lang", "ru")
page = c.get(f"/orders/{oid}/documents?doc=vat").data.decode()
check("D7", "Documents in Russian", "Счёт-фактура" in page and "Сто четырнадцать тысяч тенге 00 тиын" in page,
      "title and the sum in Russian words")

check("D8", "Sum in words",
      words_en(1250000) == "One million two hundred fifty thousand tenge 00 tiyn"
      and words_ru(1250000) == "Один миллион двести пятьдесят тысяч тенге 00 тиын"
      and words_ru(21000) == "Двадцать одна тысяча тенге 00 тиын"
      and words_ru(2002) == "Две тысячи два тенге 00 тиын"
      and words_ru(5011000) == "Пять миллионов одиннадцать тысяч тенге 00 тиын",
      "EN and RU, 1 / 2 / 5 forms: тысяча, тысячи, тысяч")

c2 = app.test_client()
c2.post("/login", data={"email": "other@example.com", "password": "Steppe2026x"})
c2.post("/order/1", data={"quantity": "1", "order_token": "d9"})
oid2 = one(db, "SELECT MAX(order_id) FROM Orders")
c2.post(f"/orders/{oid2}/cancel")
page = c2.get(f"/orders/{oid2}/documents").data.decode()
check("D9", "Cancelled order", "No documents for a cancelled order" in page, "nothing to print")

print(f"{'test':<6}{'case':<42}{'result':<8}details")
for r in results:
    print(f"{r[0]:<6}{r[1]:<42}{r[2]:<8}{r[3]}")
print(f"\n{sum(r[2] == 'PASS' for r in results)} of {len(results)} tests passed")
