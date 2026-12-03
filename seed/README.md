# Demo data (seed)

Owner: **Shointay Aigerim**

| What | Where | When it is added |
|---|---|---|
| Tables, 74 products with features and photos, staff accounts, 5 week-9 customers and 7 orders | `schema/01_shop.sql` … `schema/08_profile_upgrade.sql` | automatically when the site starts |
| 3 companies, 6 customers who can log in, about 30 orders of the last 2 months with payments, deliveries and reviews | `seed/seed_demo.py` | `python seed/seed_demo.py` (once) |

```
python seed/seed_demo.py            # add the demo data
python seed/seed_demo.py --reset    # delete shop.db and start from zero
```

## Demo accounts (study project only, not real passwords)

| Role | Email | Password |
|---|---|---|
| Customer of a company (B2B) | dana@demo.onlineshop.kz | Demo2026x |
| Private customer | aruzhan@demo.onlineshop.kz | Demo2026x |
| Manager | manager@onlineshop.kz | Manager123 |
| Courier | courier@onlineshop.kz | Courier123 |
| Admin | admin@onlineshop.kz | Admin123 |

The data is the same on every computer (fixed random seed). Prices follow the same wholesale rules as the
website, passwords are stored only as scrypt hashes.
