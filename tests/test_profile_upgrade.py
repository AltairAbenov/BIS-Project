"""
Tests: profile upgrade - customer account, company details, profile photo, numbers for every role
(owner: Yeleussizova Zhannur, week 14).
Each test runs the real website on a fresh temporary database (shop.db is not changed).
Run from the project folder:  python tests/test_profile_upgrade.py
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
from shop.profile.profile import AVATAR_DIR  # noqa: E402

results = []
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
made = []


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


def register(app, email, **extra):
    c = app.test_client()
    data = dict(full_name="Aruzhan Bekova", email=email, phone="", address="Almaty, Abay 10",
                password="Steppe2026x", password2="Steppe2026x")
    data.update(extra)
    c.post("/register", data=data)
    return c


atexit.register(lambda: [os.remove(f) for f in made if os.path.exists(f)])
app, db = new_site()

# ---------- customer account ----------
c = register(app, "aruzhan@example.com")
c.post("/order/1", data={"quantity": "1", "order_token": "pu-1"})
page = c.get("/account").data.decode()
check("PU1", "Customer opens My account", "My account" in page and "Private buyer" in page and "Last orders" in page
      and "12 000" in page, "menu link, numbers and the last order")

guest = app.test_client().get("/account")
staff = app.test_client()
staff.post("/login", data={"email": "manager@onlineshop.kz", "password": "Manager123"})
check("PU2", "Guest and staff open /account", guest.status_code == 302 and "/login" in guest.headers["Location"]
      and staff.get("/account").status_code == 302, "guest -> log in, staff -> their own pages")

r = c.post("/account/details", data={"full_name": "Aruzhan Bekova", "phone": "87075554433", "address": "Astana, Mangilik El 8"})
bad = c.post("/account/details", data={"full_name": "R2D2", "phone": "123", "address": "x"})
check("PU3", "Change details", r.status_code == 302
      and one(db, "SELECT address FROM Customers WHERE email = 'aruzhan@example.com'") == "Astana, Mangilik El 8"
      and one(db, "SELECT phone FROM Customers WHERE email = 'aruzhan@example.com'") == "+7 707 555 44 33"
      and bad.status_code == 400 and b"Letters only" in bad.data, "saved; wrong name / phone / address refused")

dup = c.post("/account/company", data={"company_name": "Steppe Copy LLP", "bin": "210240012345", "legal_address": "Almaty 1"})
r = c.post("/account/company", data={"company_name": "Bekova IP", "bin": "880101300123", "legal_address": "Astana, Kabanbay 1"})
check("PU4", "Private buyer adds a company (B2B)", b"already registered" in dup.data and r.status_code == 302
      and one(db, "SELECT co.bin FROM Customers c JOIN Companies co ON co.company_id = c.company_id "
                  "WHERE c.email = 'aruzhan@example.com'") == "880101300123", "BIN of another company refused, own BIN linked")

r = c.post("/account/company", data={"company_name": "Bekova and Partners IP", "bin": "000000000000", "legal_address": "Astana, Kabanbay 2"})
check("PU5", "Company name changes, BIN does not", r.status_code == 302
      and one(db, "SELECT name FROM Companies WHERE bin = '880101300123'") == "Bekova and Partners IP"
      and one(db, "SELECT COUNT(*) FROM Companies WHERE bin = '000000000000'") == 0, "the BIN identifies the company")

wrong = c.post("/account/password", data={"current": "nope", "new": "NewPass2026", "repeat": "NewPass2026"})
c.post("/account/password", data={"current": "Steppe2026x", "new": "NewPass2026", "repeat": "NewPass2026"})
ok = app.test_client().post("/login", data={"email": "aruzhan@example.com", "password": "NewPass2026"})
check("PU6", "Customer changes the password", b"current password is wrong" in wrong.data and ok.status_code == 302,
      "wrong current password refused, the new one works")

# ---------- profile photo ----------
r = c.post("/account/avatar", data={"avatar": (io.BytesIO(PNG), "me.png")}, content_type="multipart/form-data")
avatar = one(db, "SELECT avatar FROM Customers WHERE email = 'aruzhan@example.com'") or ""
made.append(os.path.join(AVATAR_DIR, os.path.basename(avatar)))
header = c.get("/").data.decode()
check("PU7", "Upload a profile photo", r.status_code == 302 and avatar.startswith("avatars/")
      and os.path.exists(made[-1]) and avatar in header, "saved with a random name, shown in the header")

fake = c.post("/account/avatar", data={"avatar": (io.BytesIO(b"GIF89a fake"), "me.png")}, content_type="multipart/form-data")
big = c.post("/account/avatar", data={"avatar": (io.BytesIO(PNG + b"0" * 1024 * 1024), "big.png")}, content_type="multipart/form-data")
check("PU8", "Wrong file / bigger than 1 MB", fake.status_code == 400 and b"Only JPG, PNG or WEBP" in fake.data
      and big.status_code == 400 and b"bigger than 1 MB" in big.data, "both refused, the old photo stays")

c.post("/account/avatar", data={"remove": "1"})
check("PU9", "Remove the photo", one(db, "SELECT avatar FROM Customers WHERE email = 'aruzhan@example.com'") is None
      and not os.path.exists(made[-1]), "column cleared, file deleted")

# ---------- staff ----------
courier = app.test_client()
courier.post("/login", data={"email": "courier@onlineshop.kz", "password": "Courier123"})
page = courier.get("/manager/profile/").data.decode()
courier.post("/manager/profile/avatar", data={"avatar": (io.BytesIO(PNG), "c.png")}, content_type="multipart/form-data")
staff_avatar = one(db, "SELECT avatar FROM Staff WHERE email = 'courier@onlineshop.kz'") or ""
made.append(os.path.join(AVATAR_DIR, os.path.basename(staff_avatar)))
admin = app.test_client()
admin.post("/login", data={"email": "admin@onlineshop.kz", "password": "Admin123"})
admin_page = admin.get("/manager/profile/").data.decode()
check("PU10", "Courier and admin see their own numbers", "Delivered by me" in page and "Orders today" not in page
      and staff_avatar.startswith("avatars/") and "Active couriers" in admin_page and "companies (B2B)" in admin_page,
      "deliveries for the courier, accounts for the admin, staff photo works too")

print(f"{'test':<6}{'case':<44}{'result':<8}details")
for r in results:
    print(f"{r[0]:<6}{r[1]:<44}{r[2]:<8}{r[3]}")
print(f"\n{sum(r[2] == 'PASS' for r in results)} of {len(results)} tests passed")
