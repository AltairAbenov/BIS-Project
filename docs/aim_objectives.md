# Aim and objectives

Owner of the document: **Yeleussizova Zhannur** (End-term)

## Problem and users
Small and medium companies in Kazakhstan (LLP / TOO and IP) and private buyers need computers, PC parts,
network equipment and software. In a general marketplace a company does not get one seller with its BIN,
VAT and accounting documents in one place, PC parts are not checked for compatibility, and prices for big
quantities are not shown. Inside the shop, managers, couriers and the admin need one system instead of
spreadsheets.

## Aim
Build a web shop where companies and private buyers in Kazakhstan can find, build and order IT equipment
with the right business documents, and where the staff manage orders, stock, deliveries and accounts in one system.

## Objectives (each one can be checked)
1. A customer finds a product among 74+ products by name, brand or feature, with a price range, "in stock only"
   and 5 kinds of sorting. — `tests/test_search_courier.py` S1–S7
2. The PC builder checks 6 compatibility rules (socket, memory type, board size, graphics card length,
   power supply, integrated graphics) before the build goes to the cart. — `tests/test_new_front.py` F8–F11
3. The whole cart becomes **one order in one database transaction**; the order can be paid or cancelled, and
   the invoice, VAT invoice, waybill and act can be printed. — `test_new_front.py` F3–F5, `test_documents.py`
4. Every role sees only its own pages, checked on the server: customer, manager (orders, products),
   courier (deliveries), admin (create, disable, reset password, delete staff accounts). — `test_manager_account.py`,
   `test_admin.py`, `test_admin_accounts.py`
5. The site works in English and Russian, passwords are stored only as scrypt hashes, log in is locked after
   5 wrong passwords, and all 151 automatic tests pass. — `test_security.py`, `python tests/run_all.py`
