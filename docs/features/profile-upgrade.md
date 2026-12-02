# Profile upgrade + ERD week 14 — week 14

Owner: **Yeleussizova Zhannur**

Task from the table: *"upgrade"* — the profile of week 13 (managers only) became a profile for everybody.

## My account for customers `/account`
Menu **My account** after logging in as a customer.
- Own numbers: orders, paid sum, orders waiting for payment, reviews; the last 3 orders.
- **My details**: name, phone, delivery address (the same rules as registration); the email is the login and does not change.
- **Company (B2B)**: a company customer changes the company name and legal address; the **BIN does not change**
  (it identifies the company in documents). A private buyer can **add a company** later: BIN of 12 digits,
  a BIN that is already registered is refused (UNIQUE).
- **Change password**: the current password must be right.

## Profile photo (everybody)
- JPG / PNG / WEBP up to **1 MB**. The type is checked by the first bytes, the file gets a random name
  (`shop/static/img/avatars/`), the old photo file is deleted. The photo is shown in the header of the site.
- **Remove** returns the first letters of the name.
- New columns `Staff.avatar`, `Customers.avatar` (`schema/08_profile_upgrade.sql`).

## Numbers for every role (`/manager/profile/`)
- manager — the shop summary (week 13);
- courier — delivered by me, this month, on the way, orders waiting for a courier;
- admin — active managers and couriers, disabled accounts, customers and companies.

## ERD week 14
`docs/erd/erd_week14.png` — all 13 tables after the week 14 tasks of the whole team:
new tables **Companies**, **Admin_Actions**, **Login_Attempts**, **App_Settings** (purple)
and the new columns (green): Products brand / image / descriptions / added_by, Customers company_id / avatar,
Staff must_change_password / deleted_at / avatar, password hashes now scrypt, wholesale unit_price.

## Files
`shop/profile/__init__.py`, `shop/profile/profile.py`, `shop/profile/routes.py`,
`shop/templates/profile/profile.html`, `shop/templates/profile/account.html`, `shop/templates/profile/_avatar.html`,
`shop/templates/base.html` (photo in the header), `shop/static/css/profile.css`, `shop/static/js/profile.js`,
`shop/translations/profile.ru.json`, `schema/08_profile_upgrade.sql`, `docs/erd/erd_week14.png`.

## Tests
`python tests/test_profile_upgrade.py` — 10 cases (PU1–PU10). The week 13 profile tests still pass.
