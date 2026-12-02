# Reset a staff password, delete an account — week 14

Owner: **Bakyt Aiganym**

Task from the table: *"reset the password of staff members / delete an account"*.
Log in as `admin@onlineshop.kz` / `Admin123` → **Staff accounts**.

## Reset password (key button)
- The admin confirms → the site makes a **random temporary password** (12 letters and digits,
  module `secrets`) and shows it **once** on the page. It is stored only as a hash and is never
  put into the cookie, the URL or a log. The old password stops working at once.
- `Staff.must_change_password = 1`: after logging in with the temporary password the person
  can open only the page **Choose your password** (`/admin/password/new`); every other page
  leads there. The new password: 8+ characters with a letter and a digit, not the temporary one.
- The admin cannot reset their own password here (they use My profile).

## Delete account (bin button)
- An account **without history** is deleted from the database.
- A courier **with deliveries** cannot be deleted: `Deliveries.courier_id` is a FOREIGN KEY with
  RESTRICT, the history of orders must stay. Such an account is **anonymised**: the name becomes
  "Deleted account N", the email is replaced (so it can be used again), the password is destroyed,
  the account is switched off and gets `deleted_at`.
- The admin cannot delete their own account or the last admin.

## Admin log
Table **Admin_Actions** (`schema/07_admin_accounts.sql`): who did what (reset password, delete,
anonymise, disable, enable) with which account and when. The last actions are shown under the list.

## Files
`shop/admin/__init__.py` (the "choose your password first" rule), `shop/admin/accounts.py`,
`shop/admin/routes.py`, `shop/templates/admin/staff.html`, `shop/templates/admin/new_password.html`,
`shop/static/css/admin.css`, `shop/translations/admin.ru.json`, `schema/07_admin_accounts.sql`.

## Tests
`python tests/test_admin_accounts.py` — 11 cases (RA1–RA11).
