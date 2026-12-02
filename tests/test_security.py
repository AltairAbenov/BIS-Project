"""
Tests: password hashing and overall security (owner: Khassanov Ramazan, week 14).
Each test runs the real website on a fresh temporary database (shop.db is not changed).
Run from the project folder:  python tests/test_security.py
"""
import atexit
import glob
import os
import re
import sqlite3
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from shop import create_app  # noqa: E402

results = []
MANAGER = ("manager@onlineshop.kz", "Manager123")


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


def run(path, query, *args):
    con = sqlite3.connect(path)
    con.execute(query, args)
    con.commit()
    con.close()


def login(c, email, password, next_page=None):
    return c.post("/login" + (f"?next={next_page}" if next_page else ""), data={"email": email, "password": password})


def register(c, email, password):
    return c.post("/register", data=dict(full_name="Safe Buyer", email=email, phone="", address="Almaty, Abay 1",
                                         password=password, password2=password))


# ---------- 1. passwords are hashed ----------
app, db = new_site()
c = app.test_client()
register(c, "safe@example.com", "Steppe2026x")
h = one(db, "SELECT password_hash FROM Customers WHERE email = 'safe@example.com'")
check("SC1", "New password is stored as scrypt", h.startswith("scrypt:") and "Steppe2026x" not in h
      and len(h.split("$")[1]) >= 16, "scrypt with a random salt, the password itself is not stored")

before = one(db, "SELECT password_hash FROM Staff WHERE email = ?", MANAGER[0])
r = login(app.test_client(), *MANAGER)
after = one(db, "SELECT password_hash FROM Staff WHERE email = ?", MANAGER[0])
again = login(app.test_client(), *MANAGER)
check("SC2", "Old pbkdf2 hash upgraded at log in", before.startswith("pbkdf2:") and after.startswith("scrypt:")
      and r.status_code == 302 and again.status_code == 302, "pbkdf2 -> scrypt, the same password still works")

c2 = app.test_client()
register(c2, "x1@example.com", "Password1")
register(c2, "aigerim.s@example.com", "aigerim.s2026")
check("SC3", "Common password / email name in the password",
      one(db, "SELECT COUNT(*) FROM Customers WHERE email IN ('x1@example.com', 'aigerim.s@example.com')") == 0,
      "Password1 and aigerim.s2026 rejected at registration")

# ---------- 2. the same answer for a wrong email and a wrong password ----------
t0 = time.perf_counter()
no_user = login(app.test_client(), "nobody@example.com", "Whatever123").data
t1 = time.perf_counter()
bad_pw = login(app.test_client(), "safe@example.com", "Whatever123").data
t2 = time.perf_counter()
same = b"Wrong email or password" in no_user and b"Wrong email or password" in bad_pw
check("SC4", "Wrong email = wrong password", same and (t1 - t0) > 0.3 * (t2 - t1),
      f"same message; {1000 * (t1 - t0):.0f} ms vs {1000 * (t2 - t1):.0f} ms (a fake hash is checked)")

# ---------- 3. brute force ----------
app, db = new_site()
c = app.test_client()
for i in range(5):
    login(c, MANAGER[0], f"guess{i}")
locked = login(c, *MANAGER)                       # even the right password is not checked now
other = login(app.test_client(), "courier@onlineshop.kz", "Courier123")
check("SC5", "5 wrong passwords lock the email", locked.status_code == 429 and b"Too many wrong passwords" in locked.data
      and other.status_code == 302, "6th try refused (HTTP 429), another account works")

run(db, "UPDATE Login_Attempts SET attempted_at = datetime('now', 'localtime', '-20 minutes')")
check("SC6", "Lock ends after 15 minutes", login(app.test_client(), *MANAGER).status_code == 302
      and one(db, "SELECT COUNT(*) FROM Login_Attempts WHERE success = 1 AND email = ?", MANAGER[0]) == 1,
      "the right password works again; attempts are logged without passwords")

r = login(app.test_client(), "' OR 1=1 --", "' OR '1'='1")
check("SC7", "SQL injection in the log in form", r.status_code == 200 and b"Wrong email or password" in r.data,
      "values go into SQL as parameters (?)")

# ---------- 4. redirects, CSRF, headers, cookies ----------
r1 = login(app.test_client(), "courier@onlineshop.kz", "Courier123", next_page="//evil.example.com/x")
r2 = login(app.test_client(), "courier@onlineshop.kz", "Courier123", next_page="/courier/")
check("SC8", "No redirect to another website", "evil" not in r1.headers["Location"] and r2.headers["Location"].endswith("/courier/"),
      f"next=//evil... -> {r1.headers['Location']}")

c = app.test_client()
register(c, "buyer@example.com", "Steppe2026x")
c.post("/order/1", data={"quantity": "1", "order_token": "csrf-1"})
oid = one(db, "SELECT MAX(order_id) FROM Orders")
evil = c.post(f"/orders/{oid}/cancel", headers={"Origin": "https://evil.example.com"})
own = c.post(f"/orders/{oid}/cancel", headers={"Origin": "http://localhost"})
check("SC9", "Form sent from another website (CSRF)", evil.status_code == 403 and own.status_code == 302
      and one(db, "SELECT payment_status FROM Orders WHERE order_id = ?", oid) == "cancelled",
      "foreign Origin -> 403, own site -> works")

page = c.get("/")
cookie = c.post("/login", data={"email": "buyer@example.com", "password": "Steppe2026x"}).headers.get("Set-Cookie", "")
check("SC10", "Security headers and cookie flags",
      "script-src 'self'" in page.headers.get("Content-Security-Policy", "") and page.headers.get("X-Frame-Options") == "DENY"
      and page.headers.get("X-Content-Type-Options") == "nosniff" and page.headers.get("Cache-Control") == "no-store"
      and "HttpOnly" in cookie and "SameSite=Lax" in cookie, "CSP, no framing, nosniff, no-store; HttpOnly + SameSite=Lax")

key = one(db, "SELECT value FROM App_Settings WHERE name = 'secret_key'")
app2 = create_app(database=db)
check("SC11", "Secret key is random and not in the code", app.secret_key == key == app2.secret_key
      and len(key) == 64 and app.secret_key != "change-this-key-before-real-use", "64 hex chars in App_Settings of this computer")

c = app.test_client()
login(c, "courier@onlineshop.kz", "Courier123")
with c.session_transaction() as s:
    s["seen"] = int(time.time()) - 3 * 3600
r = c.get("/courier/")
check("SC12", "Session ends after 2 hours without activity", r.status_code == 302 and "/login" in r.headers["Location"],
      "redirected to log in")

# ---------- 5. no inline scripts: the strict CSP can stay on ----------
inline = []
for path in glob.glob(os.path.join(ROOT, "shop", "templates", "**", "*.html"), recursive=True):
    text = open(path, encoding="utf-8").read()
    if re.search(r"<script(?![^>]*\bsrc=)[^>]*>", text) or re.search(r'\son[a-z]+="', text) or 'style="' in text:
        inline.append(os.path.relpath(path, ROOT))
check("SC13", "No inline JavaScript or styles in templates", not inline, f"found in: {inline}" if inline else "all templates clean")

print(f"{'test':<6}{'case':<46}{'result':<8}details")
for r in results:
    print(f"{r[0]:<6}{r[1]:<46}{r[2]:<8}{r[3]}")
print(f"\n{sum(r[2] == 'PASS' for r in results)} of {len(results)} tests passed")
