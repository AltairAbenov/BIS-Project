# Password hashing and overall security — week 14

Owner: **Khassanov Ramazan**

Task from the table: *"hash passwords / overall security"*. Code: `shop/security.py`
(a Blueprint, so it is switched on automatically — `shop/__init__.py` did not change).

## Passwords
- Stored only as a **hash with a random salt**, method **scrypt** (slow and memory-hard,
  so guessing on a video card is expensive). The password itself is never stored or logged.
- Hashes from weeks 10–13 (pbkdf2) are **upgraded to scrypt automatically** the next time the
  person logs in with the right password — nobody has to change the password.
- Registration refuses the most common passwords (`Password1`, `qwerty123`, ...) and a password
  that contains the email name.
- The log in answer is the same for "no such email" and "wrong password" (**"Wrong email or password."**),
  and it takes the same time: for an unknown email a fake hash is checked.

## Brute force
- Every log in attempt is written to **Login_Attempts** (email, IP, time, right / wrong — never the password),
  `schema/06_security.sql`.
- **5 wrong passwords** for one email in 15 minutes → the email is locked for 15 minutes (HTTP 429);
  during the lock even the right password is not checked. 30 wrong tries from one IP → locked too.

## Session and cookies
- The **secret key** of the session cookie is random for every computer: it is made on the first start
  and kept in the local `shop.db` (table **App_Settings**), not in the code and not on GitHub.
  `SECRET_KEY` from the environment is used if it is set.
- Cookie flags: **HttpOnly** (JavaScript cannot read it), **SameSite=Lax**, **Secure** when `HTTPS=1`.
- A session without activity for **2 hours** ends.
- A new session on every log in (the old cookie cannot be reused).

## Requests and pages
- **CSRF**: a form sent from another website is refused (Origin / Referer check) — together with SameSite=Lax.
- **Open redirect**: `?next=` after log in can lead only to a page of this site (`/cart` yes, `//evil.com` no).
- **Security headers** on every page: Content-Security-Policy (only our own scripts, styles, fonts and
  pictures, no inline scripts), `X-Frame-Options: DENY` (no clickjacking), `nosniff`, `Referrer-Policy`,
  `Permissions-Policy`. The new front has no inline JavaScript, so the strict policy works.
- Pages of a logged-in person are not cached (`no-store`): "Back" after "Log out" shows nothing private.
- Requests bigger than 4 MB are refused.

## Already safe from weeks 9–13 (checked again)
SQL values always as parameters `?`; roles checked on the server (`role_required`), a disabled account
loses access at once; customers see only their own orders; prices and totals are calculated on the server;
one successful payment per order (unique index).

## Tests
`python tests/test_security.py` — 13 cases (SC1–SC13): scrypt hash, pbkdf2 → scrypt upgrade, weak passwords,
same answer for a wrong email and a wrong password, lock after 5 wrong passwords and unlock after 15 minutes,
SQL injection, open redirect, CSRF, headers and cookie flags, random secret key, 2 hours timeout,
no inline scripts in templates.
