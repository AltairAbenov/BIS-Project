# Testing

Owner of the document: **Bakyt Aiganym** (End-term)

Run everything: `python tests/run_all.py` → **151 of 151 tests passed in 13 files**.
Every test file starts the real website on a new temporary database, so `shop.db` is never changed,
and prints a table "test – case – PASS / FAIL – details".

| File | Owner | What it checks | Cases |
|---|---|---|---|
| test_payments.py | Khassanov Ramazan | `record_payment()`: paid, failed, no order, double payment, cancel | 11 |
| test_payment_process.py | Khassanov Ramazan | the whole payment process through the website (W1–W13) | 13 |
| test_security.py | Khassanov Ramazan | scrypt, hash upgrade, lockout, SQL injection, CSRF, open redirect, headers, timeout | 13 |
| test_documents.py | Khassanov Ramazan | invoice, VAT invoice, waybill, act; access; sum in words | 9 |
| test_uniqueness.py | Shointay Aigerim | unique products and features, double click → one order | 7 |
| test_manager_account.py | Shointay Aigerim | staff log in, roles, 403, manager dashboard | 10 |
| test_manager_products.py | Shointay Aigerim | adding products with photo and features, wholesale prices, VAT | 14 |
| test_search_courier.py | Abenov Altair | search by features, price range, sorting; courier page | 15 |
| test_new_front.py | Abenov Altair | cart → one order, comparison, PC builder rules, B2B registration, EN / RU | 17 |
| test_admin.py | Bakyt Aiganym | create, disable, enable staff accounts | 11 |
| test_admin_accounts.py | Bakyt Aiganym | reset password, must choose own password, delete / anonymise, admin log | 11 |
| test_manager_profile.py | Yeleussizova Zhannur | staff profile, details, password change | 10 |
| test_profile_upgrade.py | Yeleussizova Zhannur | customer account, company details, profile photo, numbers per role | 10 |

## Checked by hand before the demo
- every page in English and Russian, on a laptop (1366 px) and a phone (390 px);
- the browser console has no errors (the Content-Security-Policy allows only our own scripts);
- documents are printed to PDF with Ctrl+P;
- `python seed/seed_demo.py --reset`, then log in with every demo account from `seed/README.md`.
