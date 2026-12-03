# Online Shop

| | |
|---|---|
| **Lecture time** | Thursday 8:00-11:00 |
| **Group** | Online Shop |
| **Team** | 12 |
| **Project** | Online Shop — IT equipment for business and home (Basics of Information Systems, KBTU 2026) |

| Student ID | GitHub username | My contribution |
|---|---|---|
| 24B031590 | AltairAbenov | Customer side and the new front: catalog and search, product page, cart → one order, PC builder, comparison, B2B registration, EN / RU, courier page |
| 24B032117 | ashointay | Catalog rules and manager: stock and quantity checks, unique products and features, staff roles, manager dashboard, adding products from the site, wholesale prices and VAT, demo data (`seed/`) |
| 24B032098 | kuwloveu | Payments and security: Payments table, `record_payment()`, payment page, cancellation, order documents, scrypt passwords, lockout, CSRF / CSP, `.env.example`, `AI_USAGE.md` |
| 24B031680 | charli-zhanka | Admin panel and testing: staff accounts (create, disable, reset password, delete), admin log, test reports, `tests/run_all.py` |
| 24B031741 | 0141108a | Design documents and profile: ERDs, user flows, use-case diagram, aim / competitors / SWOT, staff profile, customer account, profile photos |

## What the system does
A web shop for companies (by BIN) and private buyers in Kazakhstan. A customer searches 74 products, builds a PC
in the constructor (incompatible parts are shown at once), compares products, puts them into the cart and
places **one order** for the whole cart, pays or cancels it, prints the invoice / VAT invoice / waybill / act
and leaves a review after paying. The manager sees all orders and payment attempts and adds products from
the website; the courier delivers paid orders; the admin manages staff accounts. The site is in English and Russian.

## How to run
Python 3.10+.
```
pip install -r requirements.txt
python seed/seed_demo.py      # demo companies, customers and orders (once)
python run.py                 # open http://127.0.0.1:5000
python tests/run_all.py       # 151 automatic tests
```
Optional settings: copy `.env.example` to `.env` (never commit `.env`).
Demo accounts (study project only): see [`seed/README.md`](seed/README.md) —
customer `dana@demo.onlineshop.kz` / `Demo2026x`, admin `admin@onlineshop.kz` / `Admin123`.

## Demo components

| Component | Status | Where |
|---|---|---|
| 5+ functions | **Works** — search, PC builder, cart → order, payment and cancellation, documents, reviews, comparison, B2B registration, profile | `shop/customer/`, `shop/payments/`, `shop/profile/` |
| Multi-language | **Works** — EN / RU switch in the header, every page and message | `shop/i18n.py`, `shop/translations/` |
| Search | **Works** — name, brand, category **and features**, price range, in stock, 5 sortings | `shop/customer/search.py` |
| Admin panel | **Works** — staff accounts: create, disable / enable, reset password, delete; admin log. Plus manager dashboard and product management | `shop/admin/`, `shop/manager/` |

## Repository map
| Folder / file | What |
|---|---|
| `shop/` | the code (Flask app, one folder per part of the site) — this is our `src/` |
| `schema/` | database tables, applied in name order |
| `seed/` | demo data for the presentation |
| `tests/` | automatic tests, `run_all.py` |
| `docs/` | aim and objectives, competitors and SWOT, use-case, ER and architecture diagrams, feature notes |
| `AI_USAGE.md` | which AI we used, for what, and what we checked or changed |
| `.env.example`, `.gitignore` | settings template; `.env`, `shop.db` and uploaded photos are not committed |

## Project structure and owners

| Folder / file | What it is | Owner |
|---|---|---|
| `shop/customer/` | main page, search, product page, cart, comparison, PC builder, ordering, ratings and feedback, registration (B2B) | 24B031590 |
| `shop/i18n.py`, `shop/translations/` | language switch EN / RU; one translation file per part | 24B031590 (each member adds the texts of their part) |
| `shop/templates/_ui.html`, `shop/static/` (css, js, fonts, img) | the design of the site (week 14) | 24B031590 |
| `shop/catalog/` | quantity and warehouse stock, unique products / features / orders | 24B032117 |
| `shop/payments/`, `shop/security.py` | payment page, payment attempts, order cancellation, documents; security rules | 24B032098 |
| `tests/` | automatic tests | each test file names its owner |
| `shop/manager/` | manager dashboard, products | 24B032117 |
| `shop/admin/` | staff accounts | 24B031680 |
| `shop/profile/` | staff profile, customer account | 24B031741 |
| `docs/` | ERD, user-flow, use-case diagrams, aim, SWOT | 24B031741 |
| `shop/__init__.py`, `shop/db.py`, `shop/nav.py`, `shop/templates/base.html`, `shop/static/css/base.css` | shared core | whole team |
| `shop/auth.py` | log in / log out, access rules | whole team |
| `schema/` | database: one SQL file per feature, applied in name order | whole team |

Rules that keep branches from colliding:
- each part of the site is its own folder with its own Blueprint (`bp`) — it is registered automatically;
- each part adds its menu links with `nav.add_link(...)`, nobody edits `base.html` for that;
- a new database feature is a **new** file in `schema/` (`02_...sql`, `03_...sql`), never an edit of an old one;
- each part has its own CSS file in `shop/static/css/` and adds it with `{% block styles %}`;
- every text on a page goes through `_()`, and its Russian text is added to the part's own
  file `shop/translations/<part>.ru.json`;
- no inline `<script>` or `style="..."` in templates: scripts live in `shop/static/js/`;
- each member describes their feature in their own file `docs/features/<feature>.md`
  (how to use it, demo data, tests) — so nobody has to edit this README in a branch.

## How we work with Git

- `main` always works. Nobody pushes to `main` directly.
- Every task is done in its own branch named `name/task`, e.g. `ramazan/security`.
- When the task works, push the branch and open a **Pull Request** into `main`.
  Another member looks at it, then it is merged.
- Before starting a new task: `git checkout main` and `git pull`, then create the new branch.

## Show the evidence (database)

```
python scripts/show_customers.py   # customers
python scripts/show_orders.py      # orders with products and status, stock left
python scripts/show_payments.py    # manager view: payment attempts per order
python tests/test_payments.py      # payment and cancellation tests
python tests/test_uniqueness.py    # uniqueness and product-feature tests
```

## History

- Week 9 — database design: tables, keys, ERD (Task 9)
- Week 10 — main page and registration; Payments table
- Week 11 — log in, ordering, warehouse checks, payment function
- Week 12 — payment page, cancellation, search / filter / sort, product features, ratings and feedback, uniqueness rules
- Week 13 — project moved to GitHub; each member works in their own branch
- Week 14 — new front (AziYa design), EN / RU, PC builder, cart, comparison, B2B companies;
  products added by the manager, wholesale prices, password hashing and security, documents,
  reset / delete staff accounts, customer account and profile photos
- End-term — `docs/` (aim, competitors, SWOT, use-case, architecture), `seed/`, `AI_USAGE.md`, `.env.example`
