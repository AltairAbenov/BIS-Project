"""
Wholesale prices and VAT (owner: Shointay Aigerim, week 14 - B2B idea of the new front).

Pure functions: no Flask and no database, so they are easy to test and explain.

- Wholesale discount for one line of an order:
      from 10 pieces  -5 %
      from 50 pieces  -10 %
  Software licenses and services always have a fixed price.
- VAT in Kazakhstan is 12 %, and the prices in the catalog already include it.
  vat_included() says how much VAT is inside a sum: 112 ₸ -> 12 ₸.
"""
VAT_RATE = 12                       # %
WHOLESALE = [(50, 10), (10, 5)]     # (from how many pieces, discount %), checked from the top
NO_DISCOUNT = ("Software", "Services")


def discount_percent(category, qty):
    if category in NO_DISCOUNT:
        return 0
    for min_qty, pct in WHOLESALE:
        if qty >= min_qty:
            return pct
    return 0


def unit_price(price, category, qty):
    """Price of one piece for this quantity, rounded to whole tenge."""
    return round(price * (100 - discount_percent(category, qty)) / 100)


def vat_included(total):
    """How much VAT is inside a price that already includes it."""
    return round(total * VAT_RATE / (100 + VAT_RATE))


def tiers(price, category):
    """Rows for the price table on the product page: [(from qty, discount %, price per piece)]."""
    if category in NO_DISCOUNT:
        return []
    rows = [(1, 0, price)]
    for min_qty, pct in sorted(WHOLESALE):
        rows.append((min_qty, pct, unit_price(price, category, min_qty)))
    return rows
