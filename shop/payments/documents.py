"""
Documents of an order for accounting (owner: Khassanov Ramazan, week 14 - B2B idea of the new front).

  invoice  - invoice for payment             (any order that is not cancelled)
  vat      - VAT invoice                     (after the payment)
  waybill  - waybill for the goods           (after the payment, only if there are goods)
  act      - act of completed services       (after the payment, only if there are services)

Who can open them: the customer of the order (customers see only their own orders)
and the manager or the admin of the shop.
The page is made for printing: Ctrl+P -> "Save as PDF".
The seller details are a demo: the shop is a study project.
"""
VAT_RATE = 12
SERVICES = ("Services",)
DIGITAL = ("Software", "Services")

# demo details of the seller (fictional, printed with the note "demo")
SELLER = {
    "name": "Online Shop LLP",
    "name_ru": "ТОО «Online Shop»",
    "bin": "000000000000",
    "address": "Almaty, demo address",
    "address_ru": "г. Алматы, учебный адрес",
    "bank": "Demo Bank JSC",
    "bank_ru": "АО «Демо Банк»",
    "iban": "KZ00 000D EMO0 0000 0000",
    "bik": "DEMOKZKA",
    "kbe": "17",
    "director": "",
    "accountant": "",
}

DOCS = {
    "invoice": ("Invoice for payment", "INV"),
    "vat": ("VAT invoice", "VAT"),
    "waybill": ("Waybill", "WB"),
    "act": ("Act of completed services", "ACT"),
}


def vat_of(gross):
    """VAT inside a price that already includes it: 112 -> 12."""
    return round(gross * VAT_RATE / (100 + VAT_RATE))


def load_order(db, order_id, customer_id=None):
    """The order with its buyer and lines. customer_id given -> only this customer's order."""
    sql = ("SELECT o.order_id, o.order_date, o.payment_status, o.total_amount, o.customer_id, "
           "       c.full_name, c.email, c.phone, c.address, "
           "       co.name AS company_name, co.bin AS company_bin, co.legal_address AS company_address, "
           "       (SELECT MAX(p.paid_at) FROM Payments p WHERE p.order_id = o.order_id AND p.status = 'paid') AS paid_at, "
           "       (SELECT p.method FROM Payments p WHERE p.order_id = o.order_id AND p.status = 'paid') AS paid_by "
           "FROM Orders o JOIN Customers c ON c.customer_id = o.customer_id "
           "LEFT JOIN Companies co ON co.company_id = c.company_id WHERE o.order_id = ?")
    params = [order_id]
    if customer_id is not None:
        sql += " AND o.customer_id = ?"
        params.append(customer_id)
    order = db.execute(sql, params).fetchone()
    if order is None:
        return None, []
    items = db.execute(
        "SELECT p.name, p.brand, p.category, oi.quantity, oi.unit_price, oi.quantity * oi.unit_price AS line_total "
        "FROM Order_Items oi JOIN Products p ON p.product_id = oi.product_id WHERE oi.order_id = ? "
        "ORDER BY oi.order_item_id", (order_id,)).fetchall()
    return order, items


def available(order, items):
    """{doc: (True, "") or (False, why)} - which documents can be printed now."""
    paid = order["payment_status"] == "paid"
    goods = [i for i in items if i["category"] not in DIGITAL]
    services = [i for i in items if i["category"] in SERVICES]
    cancelled = order["payment_status"] == "cancelled"
    return {
        "invoice": (not cancelled, "the order is cancelled"),
        "vat": (paid, "after the payment"),
        "waybill": (paid and bool(goods), "after the payment" if goods else "no goods in the order"),
        "act": (paid and bool(services), "after the payment" if services else "no services in the order"),
    }


def lines_for(doc, items):
    if doc == "waybill":
        return [i for i in items if i["category"] not in DIGITAL]
    if doc == "act":
        return [i for i in items if i["category"] in SERVICES]
    return list(items)


def unit_of(category):
    return "service" if category in SERVICES else "license" if category == "Software" else "pcs"


def doc_number(doc, order_id):
    return f"{DOCS[doc][1]}-{order_id:06d}"


# ---------- the amount in words ----------

_EN_ONES = ["", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
            "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_EN_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def _en_999(n):
    words = []
    if n >= 100:
        words += [_EN_ONES[n // 100], "hundred"]
        n %= 100
    if n >= 20:
        words.append(_EN_TENS[n // 10] + ("-" + _EN_ONES[n % 10] if n % 10 else ""))
    elif n:
        words.append(_EN_ONES[n])
    return " ".join(words)


def words_en(amount):
    """1 250 000 -> 'One million two hundred fifty thousand tenge 00 tiyn'."""
    n = int(amount)
    if n == 0:
        return "Zero tenge 00 tiyn"
    parts = []
    for value, name in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"), (1, "")):
        if n >= value:
            parts.append((_en_999(n // value) + " " + name).strip())
            n %= value
    text = " ".join(parts)
    return text[0].upper() + text[1:] + " tenge 00 tiyn"


_RU_ONES_M = ["", "один", "два", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
_RU_ONES_F = ["", "одна", "две", "три", "четыре", "пять", "шесть", "семь", "восемь", "девять"]
_RU_TEENS = ["десять", "одиннадцать", "двенадцать", "тринадцать", "четырнадцать", "пятнадцать",
             "шестнадцать", "семнадцать", "восемнадцать", "девятнадцать"]
_RU_TENS = ["", "", "двадцать", "тридцать", "сорок", "пятьдесят", "шестьдесят", "семьдесят", "восемьдесят", "девяносто"]
_RU_HUNDREDS = ["", "сто", "двести", "триста", "четыреста", "пятьсот", "шестьсот", "семьсот", "восемьсот", "девятьсот"]


def _ru_form(n, forms):
    """1 тысяча, 2 тысячи, 5 тысяч."""
    n = n % 100
    if 11 <= n <= 19:
        return forms[2]
    return forms[0] if n % 10 == 1 else forms[1] if 2 <= n % 10 <= 4 else forms[2]


def _ru_999(n, female=False):
    words = [_RU_HUNDREDS[n // 100]]
    rest = n % 100
    if 10 <= rest <= 19:
        words.append(_RU_TEENS[rest - 10])
    else:
        words.append(_RU_TENS[rest // 10])
        words.append((_RU_ONES_F if female else _RU_ONES_M)[rest % 10])
    return " ".join(w for w in words if w)


def words_ru(amount):
    """1 250 000 -> 'Один миллион двести пятьдесят тысяч тенге 00 тиын'."""
    n = int(amount)
    if n == 0:
        return "Ноль тенге 00 тиын"
    parts = []
    for value, forms, female in ((10 ** 9, ("миллиард", "миллиарда", "миллиардов"), False),
                                 (10 ** 6, ("миллион", "миллиона", "миллионов"), False),
                                 (1000, ("тысяча", "тысячи", "тысяч"), True)):
        if n >= value:
            k = n // value
            parts.append(_ru_999(k, female) + " " + _ru_form(k, forms))
            n %= value
    if n:
        parts.append(_ru_999(n))
    text = " ".join(parts)
    return text[0].upper() + text[1:] + " тенге 00 тиын"
