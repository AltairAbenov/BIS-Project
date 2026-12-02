"""
Password hashing and overall security of the site (owner: Khassanov Ramazan, week 14).

Task from the table: "hash passwords / overall security".

1. Passwords
   - stored only as a hash with a random salt: scrypt (memory-hard, slow for attackers);
     hash_password() is used everywhere a password is saved
   - old hashes from weeks 10-13 (pbkdf2) are upgraded to scrypt automatically
     the next time the person logs in with the right password (needs_rehash)
   - the log in answer is the same for "no such email" and "wrong password", and it takes
     the same time (a fake hash is checked), so nobody can find out which emails exist
2. Brute force: 5 wrong passwords for one email in 15 minutes -> locked for 15 minutes
   (table Login_Attempts, schema/06_security.sql). 30 wrong tries from one IP -> locked too.
3. Session cookie
   - the secret key is random for every installation and kept in the local database
     (App_Settings), never in the code; SECRET_KEY from the environment wins if it is set
   - HttpOnly (JavaScript cannot read it), SameSite=Lax (another site cannot send our forms
     with it), Secure when the site runs on HTTPS
   - a session without activity for 2 hours ends
4. Forms sent from another website are refused (Origin / Referer check) - protection
   against CSRF together with SameSite=Lax
5. Security headers on every page: Content-Security-Policy (only our own scripts, styles,
   fonts and pictures; no inline scripts), no framing (clickjacking), nosniff, referrer policy
6. Pages of a logged-in person are not cached, so "Back" after "Log out" shows nothing private
"""
import os
import secrets
import sqlite3
from datetime import datetime, timedelta
from urllib.parse import urlparse

from flask import Blueprint, abort, flash, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

bp = Blueprint("security", __name__)

HASH_METHOD = "scrypt"
MAX_FAILS_PER_EMAIL = 5
MAX_FAILS_PER_IP = 30
LOCK_MINUTES = 15
IDLE_HOURS = 2
# a real scrypt hash of a random password: checked when the email does not exist,
# so a wrong email takes as long as a wrong password
_DUMMY_HASH = generate_password_hash(secrets.token_hex(16), method=HASH_METHOD)

CSP = ("default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
       "font-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'self'; object-src 'none'")


# ---------- passwords ----------

def hash_password(password):
    return generate_password_hash(password, method=HASH_METHOD)


# the most used passwords that still pass "8+ characters, a letter and a digit"
COMMON = {"password1", "password123", "qwerty123", "qwerty12", "abc12345", "abcd1234", "1q2w3e4r",
          "1qaz2wsx", "zaq12wsx", "a1234567", "12345678a", "123456789a", "q1w2e3r4", "admin123",
          "welcome1", "iloveyou1", "qwertyui1", "asdf1234", "passw0rd", "p@ssw0rd", "letmein1",
          "football1", "monkey123", "test1234", "user1234", "kazakhstan1", "almaty123", "astana123"}


def password_problem(password, email=""):
    """A message if the password is too easy to guess, else None (used at registration)."""
    low = password.lower()
    if low in COMMON:
        return "This password is in the list of the most common passwords. Choose another one."
    login = email.split("@")[0].lower()
    if len(login) >= 4 and login in low:
        return "The password must not contain your email name."
    return None


def needs_rehash(stored_hash):
    """True for hashes made with an older method (pbkdf2 from weeks 10-13)."""
    return not (stored_hash or "").startswith(HASH_METHOD + ":")


def check_password(stored_hash, password):
    """Compare a password with a hash. Without a hash a fake one is checked - same time."""
    if not stored_hash:
        check_password_hash(_DUMMY_HASH, password)
        return False
    return check_password_hash(stored_hash, password)


# ---------- brute force ----------

def _now():
    return datetime.now()


def locked_minutes(db, email, ip):
    """0 if this email / IP may try to log in, otherwise how many minutes are left."""
    since = (_now() - timedelta(minutes=LOCK_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
    rows = db.execute(
        "SELECT attempted_at FROM Login_Attempts WHERE email = ? AND success = 0 AND attempted_at >= ? "
        "AND attempted_at > COALESCE((SELECT MAX(attempted_at) FROM Login_Attempts "
        "                             WHERE email = ? AND success = 1), '') "
        "ORDER BY attempted_at", (email, since, email)).fetchall()
    ip_fails = db.execute(
        "SELECT COUNT(*) FROM Login_Attempts WHERE ip = ? AND success = 0 AND attempted_at >= ?",
        (ip, since)).fetchone()[0]
    if len(rows) >= MAX_FAILS_PER_EMAIL:
        # attempts during the lock are not even checked, so the lock ends 15 minutes after the 5th wrong one
        last = datetime.strptime(rows[-1][0], "%Y-%m-%d %H:%M:%S")
        return max(LOCK_MINUTES - int((_now() - last).total_seconds() // 60), 1)
    if ip_fails >= MAX_FAILS_PER_IP:
        return LOCK_MINUTES
    return 0


def record_attempt(db, email, ip, success):
    db.execute("INSERT INTO Login_Attempts (email, ip, success, attempted_at) VALUES (?, ?, ?, ?)",
               (email[:100], (ip or "?")[:45], 1 if success else 0, _now().strftime("%Y-%m-%d %H:%M:%S")))
    db.commit()


def safe_next(target, default="/"):
    """Only a page of this site: "/cart" yes, "//evil.com" or "https://evil.com" no (open redirect)."""
    if target and target.startswith("/") and not target.startswith("//") and "\\" not in target:
        return target
    return default


# ---------- app settings: secret key and cookies ----------

def secret_key(database):
    """The random secret key of this installation, made once and kept in App_Settings."""
    con = sqlite3.connect(database)
    try:
        row = con.execute("SELECT value FROM App_Settings WHERE name = 'secret_key'").fetchone()
        if row is None:
            key = secrets.token_hex(32)
            con.execute("INSERT OR IGNORE INTO App_Settings (name, value) VALUES ('secret_key', ?)", (key,))
            con.commit()
            row = con.execute("SELECT value FROM App_Settings WHERE name = 'secret_key'").fetchone()
        return row[0]
    finally:
        con.close()


@bp.record_once
def configure(state):
    """Runs once when the app is created (shop/__init__.py does not need to change)."""
    app = state.app
    app.secret_key = os.environ.get("SECRET_KEY") or secret_key(app.config["DATABASE"])
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("HTTPS") == "1",
        MAX_CONTENT_LENGTH=4 * 1024 * 1024,     # no request bigger than 4 MB (photos are up to 2 MB)
    )


# ---------- checks on every request ----------

@bp.before_app_request
def check_request():
    # 1. a form from another website (CSRF): the browser tells where the form came from
    if request.method == "POST":
        source = request.headers.get("Origin") or request.headers.get("Referer")
        if source and urlparse(source).netloc != request.host:
            abort(403)
    # 2. a logged-in session without activity for IDLE_HOURS ends
    if session.get("role"):
        now = int(_now().timestamp())
        seen = session.setdefault("seen", now)
        if now - seen > IDLE_HOURS * 3600:
            session.clear()
            flash("Your session has ended after 2 hours without activity. Please log in again.", "info")
            return redirect(url_for("auth.login", next=request.path))
        if now - seen > 60:            # write the cookie again at most once a minute
            session["seen"] = now


@bp.after_app_request
def security_headers(response):
    response.headers["Content-Security-Policy"] = CSP
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if session.get("role") and response.mimetype == "text/html":
        response.headers["Cache-Control"] = "no-store"
    return response
