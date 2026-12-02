# New front, PC builder, cart, comparison, B2B, EN / RU — week 14

Owner: **Abenov Altair**

Task from the table: *"replace the front / constructor"*.
The look of the site was taken from the AziYa design (dark theme, violet + amber),
but **the shop logic of weeks 9–13 stayed the same**: the same Flask routes, the same
SQL, the same 77 tests. New functions were added on top of it.

## 1. New front
- One shared design: `shop/static/css/base.css` (colours, buttons, cards, tables, forms)
  and small blocks in `shop/templates/_ui.html` (icons, product picture, status badge, product card).
- Every page of every member was moved to the new design, the old CSS class names still work.
- Product photos are in `shop/static/img/products/`; where to find the author and license of
  every photo: page **Photo credits** (`/credits`, from `credits.json`).
  A product without a photo gets a picture made from its category icon.
- Fonts Onest and Unbounded are stored in `shop/static/fonts/` (SIL Open Font License),
  so the site works without the internet.
- No inline JavaScript in the templates: all small scripts are in `shop/static/js/app.js`
  (confirm dialogs, live total, "show password"). Every page also works without JavaScript.

## 2. Language switch EN / RU
- Buttons **EN | RU** in the header. The choice is kept in the cookie `lang`.
- Templates show every text through `_()`: `{{ _("Log in") }}`.
- Russian texts: one file per part of the site in `shop/translations/` (`customer.ru.json`,
  `payments.ru.json`, `manager.ru.json`, ...), so two branches never edit the same file.
- Messages from Python (flash, errors) were **not changed**: the template shows them with
  `_(message)`, and a key with `{placeholders}` matches the ready message:
  `"Order #{id} is placed. You can pay for it now."` → `"Заказ №12 оформлен. Его можно оплатить."`
- Code: `shop/i18n.py`. A text without a translation is shown in English, the page never breaks.

## 3. PC builder (constructor) `/builder`
- 7 slots: processor, motherboard, memory, graphics card (optional), drive, power supply, case.
- Rules (pure function `check()` in `shop/customer/builder.py`):
  socket CPU = socket board; memory type = board memory type; board size fits the case;
  graphics card length ≤ case limit; power supply ≥ CPU + GPU + 75 W (recommended +30 %);
  no graphics card → the processor must have integrated graphics.
- The rules read normal rows of **Product_Features** (week 12): `Socket`, `Memory type`,
  `Form factor`, `TDP`, `Length`, `Wattage`, `Motherboard sizes`, `Max GPU length`.
  So a product that the manager adds with these features works in the builder too.
- The picker shows compatible parts on top and writes why the others do not fit.
- Ready builds: Office, Gaming 2K, Top 4K. **Build to cart** (+ assembly service).

## 4. Cart and checkout
- Cart in the session: only product ids and quantities; names and prices are read from the database.
- **Place order**: the whole cart becomes ONE order — `place_cart_order()` in `shop/customer/orders.py`:
  one transaction, every quantity checked, stock reduced for every line, ROLLBACK if one line fails.
  The same `order_token` rule as in week 12 stops a double click.
- A guest can fill the cart and log in later: the cart is kept (`SHOPPING_KEYS` in `shop/auth.py`).
- "Buy now" on the product page (one product = one order, week 11) still works.

## 5. Comparison `/compare`
Up to 4 products side by side, all features in one table, rows with differences highlighted,
the lowest price in green.

## 6. B2B (idea of the AziYa project)
- New table **Companies** (`schema/04_catalog_b2b.sql`): name, **BIN** (UNIQUE, exactly 12 digits —
  CHECK in the database), legal address. `Customers.company_id` → Companies (NULL = private person).
- Registration: **Company (B2B)** or **Private person**. The company and the customer are saved in
  one transaction: a BIN that already exists → nothing is saved.
- Prices include VAT 12 %; the cart and the order show how much VAT is inside.
- Demo company: *Steppe Logistics LLP*, BIN 210240012345 (customer user01@example.com).

## 7. Catalog
5 → 74 products in 16 categories (PC parts, computers, network, UPS, software, services),
277 features. New columns `Products.brand`, `image`, `description`, `description_ru`.

## Demo
- Build a PC: `/builder` → **Gaming 2K** → **Build to cart** → log in → **Place order**.
- Register a company: `/register` → Company (B2B) → BIN of 12 digits.
- Switch the language: **RU** in the header.

## Files
`shop/i18n.py`, `shop/translations/*.ru.json`, `shop/customer/` (`builder.py`, `cart.py`,
`categories.py`, `orders.py`, `routes.py`, `search.py`, `__init__.py`), `shop/auth.py` (cart kept on log in),
`shop/templates/` (all pages), `shop/static/` (css, js, fonts, img), `schema/04_catalog_b2b.sql`.
Two old checks were updated because the catalog grew: S3, S5, S6 in `tests/test_search_courier.py`,
U1, U2 in `tests/test_uniqueness.py` (they compare with the number of products before, not with 5).

## Tests
`python tests/test_new_front.py` — 17 cases (F1–F17): catalog and photos, cart → one order,
double click, too big quantity → nothing saved, guest cart after log in, comparison limit,
builder rules, builder → cart, B2B registration with a wrong / used BIN, language switch,
translated Python message, no redirect to another site.
