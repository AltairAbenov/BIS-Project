"""
Tests: the admin resets a staff password and deletes an account (owner: Bakyt Aiganym, week 14).
Each test runs the real website on a fresh temporary database (shop.db is not changed).
Run from the project folder:  python tests/test_admin_accounts.py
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
from werkzeug.security import generate_password_hash  # noqa: E402

results = []
ADMIN = ("admin@onlineshop.kz", "Admin123")
MANAGER = ("manager@onlineshop.kz", "Manager123")
COURIER = ("courier@onlineshop.kz", "Courier123")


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


app, db = new_site()
admin = client(app, *ADMIN)
manager_id = one(db, "SELECT staff_id FROM Staff WHERE email = ?", MANAGER[0])

# ---------- reset password ----------
old_hash = one(db, "SELECT password_hash FROM Staff WHERE staff_id = ?", manager_id)
page = admin.post(f"/admin/staff/{manager_id}/reset-password").data.decode()
temp = re.search(r"<code>([A-Za-z0-9]+)</code>", page)
temp = temp.group(1) if temp else ""
new_hash = one(db, "SELECT password_hash FROM Staff WHERE staff_id = ?", manager_id)
check("RA1", "Admin resets the manager password", len(temp) == 12 and new_hash != old_hash and temp not in new_hash
      and one(db, "SELECT must_change_password FROM Staff WHERE staff_id = ?", manager_id) == 1,
      "12-character temporary password shown once, stored only as a hash")

r_old = app.test_client().post("/login", data={"email": MANAGER[0], "password": MANAGER[1]})
check("RA2", "The old password stops working", b"Wrong email or password" in r_old.data, "old password refused")

m = client(app, MANAGER[0], temp)
r = m.get("/manager/")
check("RA3", "Temporary password: only the 'new password' page", r.status_code == 302 and "/admin/password/new" in r.headers["Location"]
      and m.get("/manager/products").status_code == 302, "every page leads to /admin/password/new")

r = m.post("/admin/password/new", data={"new": temp, "repeat": temp})
r2 = m.post("/admin/password/new", data={"new": "Dana2026pass", "repeat": "Dana2026pas"})
check("RA4", "Temporary password again / passwords differ", b"not the temporary one" in r.data and b"do not match" in r2.data,
      "both rejected")

r = m.post("/admin/password/new", data={"new": "Dana2026pass", "repeat": "Dana2026pass"})
check("RA5", "Manager chooses her own password", r.status_code == 302 and m.get("/manager/").status_code == 200
      and one(db, "SELECT must_change_password FROM Staff WHERE staff_id = ?", manager_id) == 0
      and app.test_client().post("/login", data={"email": MANAGER[0], "password": "Dana2026pass"}).status_code == 302,
      "dashboard opens, the new password works")

r = admin.post(f"/admin/staff/{one(db, 'SELECT staff_id FROM Staff WHERE email = ?', ADMIN[0])}/reset-password", follow_redirects=True)
check("RA6", "Admin resets own password here", b"cannot reset your own password" in r.data, "refused, use My profile")

r = client(app, *COURIER).post(f"/admin/staff/{manager_id}/reset-password")
check("RA7", "Courier tries to reset a password", r.status_code == 403, "403 Access denied")

# ---------- delete ----------
con = sqlite3.connect(db)
con.execute("INSERT INTO Staff (full_name, email, role, password_hash, created_at) VALUES "
            "('New Courier', 'new.courier@onlineshop.kz', 'courier', ?, '2026-12-01 10:00')",
            (generate_password_hash("Courier234"),))
con.commit()
new_id = con.execute("SELECT staff_id FROM Staff WHERE email = 'new.courier@onlineshop.kz'").fetchone()[0]
con.close()
admin.post(f"/admin/staff/{new_id}/delete")
check("RA8", "Delete an account without history", one(db, "SELECT COUNT(*) FROM Staff WHERE staff_id = ?", new_id) == 0
      and one(db, "SELECT action FROM Admin_Actions ORDER BY action_id DESC LIMIT 1") == "delete",
      "the row is deleted, the action is logged")

courier_id = one(db, "SELECT staff_id FROM Staff WHERE email = ?", COURIER[0])
deliveries = one(db, "SELECT COUNT(*) FROM Deliveries WHERE courier_id = ?", courier_id)
admin.post(f"/admin/staff/{courier_id}/delete")
row = sqlite3.connect(db).execute("SELECT full_name, email, is_active, deleted_at FROM Staff WHERE staff_id = ?",
                                  (courier_id,)).fetchone()
check("RA9", "Courier with deliveries: anonymised", row is not None and row[0].startswith("Deleted account")
      and row[2] == 0 and row[3] is not None and COURIER[0] not in row[1]
      and one(db, "SELECT COUNT(*) FROM Deliveries WHERE courier_id = ?", courier_id) == deliveries,
      f"{deliveries} deliveries kept, name/email removed, account off")

r = app.test_client().post("/login", data={"email": COURIER[0], "password": COURIER[1]})
page = admin.get("/admin/").data.decode()
check("RA10", "Deleted account cannot log in, email is free", b"Wrong email or password" in r.data
      and "Last admin actions" in page and "anonymise" in page, "log in refused; the email can be used again")

me = one(db, "SELECT staff_id FROM Staff WHERE email = ?", ADMIN[0])
r = admin.post(f"/admin/staff/{me}/delete", follow_redirects=True)
check("RA11", "Admin deletes own account", b"cannot delete your own" in r.data
      and one(db, "SELECT COUNT(*) FROM Staff WHERE staff_id = ?", me) == 1, "refused")

print(f"{'test':<6}{'case':<52}{'result':<8}details")
for r in results:
    print(f"{r[0]:<6}{r[1]:<52}{r[2]:<8}{r[3]}")
print(f"\n{sum(r[2] == 'PASS' for r in results)} of {len(results)} tests passed")
