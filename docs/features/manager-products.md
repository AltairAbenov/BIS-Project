# Manager adds products + wholesale prices — week 14

Owner: **Shointay Aigerim**

Task from the table: *"the manager adds a product directly from the website by herself"*.

## Products page `/manager/products`
Log in as `manager@onlineshop.kz` / `Manager123` → menu **Products**.
- All products with photo, category, price, stock and who added them; search by name or brand,
  filter by category.
- **Stock** can be changed right in the list (delivery from the supplier).
- **Add product** / **Edit**:
  - name (UNIQUE, also in other letter case — the week 12 rule), category (existing or new),
    brand, price > 0, stock ≥ 0, description in English and in Russian;
  - **photo** JPG / PNG / WEBP up to 2 MB. The type is checked by the first bytes of the file,
    not by its name; the file gets a new random name, so a name like `../../x.png` is harmless.
    Photos are saved in `shop/static/img/products/uploads/`;
  - up to 10 **features** (name + value), the same name twice is rejected.
    Names from the list (Socket, Memory type, Form factor, TDP, Length, Wattage,
    Motherboard sizes, Max GPU length) make a new PC part work in the **PC builder** at once.
- The product and its features are saved in **one transaction**: one wrong feature → nothing is saved.
- New columns `Products.added_by` (→ Staff) and `added_at` (`schema/05_manager_products.sql`):
  who added the product and when.

## Wholesale prices and VAT (B2B)
`shop/catalog/pricing.py` — pure functions:
- from **10** pieces −5 %, from **50** pieces −10 % per order line; software and services keep their price;
- VAT 12 % is already inside the prices: `vat_included(112 000) = 12 000`.
- Used when an order is saved (`place_order`, `place_cart_order`): the server calculates the
  price for the quantity, the customer only sends the quantity.
- The product page shows the price table, the cart shows the discount and the VAT.

## Files
`shop/manager/products.py`, `shop/manager/routes.py`, `shop/manager/__init__.py`,
`shop/templates/manager/products.html`, `shop/templates/manager/product_form.html`,
`shop/static/css/manager.css`, `shop/catalog/pricing.py`, `schema/05_manager_products.sql`,
`shop/translations/manager.ru.json`, `shop/translations/catalog.ru.json`.
Uses of the prices: `shop/customer/orders.py`, `shop/customer/cart.py`, `shop/customer/routes.py`,
`shop/templates/customer/product.html`, `shop/templates/customer/cart.html`, `shop/static/js/app.js`,
`shop/static/css/base.css`.

## Tests
`python tests/test_manager_products.py` — 14 cases (MP1–MP14): access, add with photo and features,
the product is on the site at once, duplicate name, duplicate feature, fake photo, wrong price and
stock, new processor in the PC builder, edit, stock update, wholesale rules, 10 mice in one order,
discount and VAT in the cart.
