# Documents of an order — week 14

Owner: **Khassanov Ramazan** (B2B idea of the new front, part of the payment area)

Order page → **Open documents** (the manager: order page in the dashboard → **Documents**).
URL: `/orders/<id>/documents?doc=invoice|vat|waybill|act`.

| Document | When |
|---|---|
| Invoice for payment (счёт на оплату) — with bank details | any order that is not cancelled |
| VAT invoice (счёт-фактура) — price without VAT and VAT 12 % on every line | after the payment |
| Waybill (накладная) — only goods | after the payment, if there are goods |
| Act of completed services (акт) — only services, e.g. PC assembly | after the payment, if there are services |

- Buyer: company name, BIN and legal address (week 14 B2B registration) or the private person.
- The sum **in words** in English and Russian (`words_en`, `words_ru` in `shop/payments/documents.py`;
  Russian forms тысяча / тысячи / тысяч).
- The language of the document follows the EN | RU switch.
- **Print / PDF**: the page is a white "paper", the header and buttons are hidden when printing.
- Access: the customer of the order (others get 404), the manager and the admin; a courier gets 403.
- The seller details are a demo: the shop is a study project.

## Files
`shop/payments/documents.py`, `shop/payments/routes.py`, `shop/templates/payments/documents.html`,
`shop/static/css/payments.css`; links in `shop/templates/customer/order_detail.html` and
`shop/templates/manager/order.html`; "Print" button in `shop/static/js/app.js`.

## Tests
`python tests/test_documents.py` — 9 cases (D1–D9).
