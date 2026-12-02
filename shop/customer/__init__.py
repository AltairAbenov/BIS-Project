"""
Customer side of the site (owner: Abenov Altair):
main page with search, product page, ordering, ratings and feedback, registration.
Week 14 (new front): cart, comparison, PC builder, B2B registration, photo credits.
"""
from flask import Blueprint

from ..nav import add_link

bp = Blueprint("customer", __name__)

SHOPPERS = ("guest", "customer")
add_link("Catalog", "customer.index", roles=SHOPPERS)
add_link("PC builder", "customer.builder_page", roles=SHOPPERS)
add_link("Comparison", "customer.compare", roles=SHOPPERS)
add_link("My orders", "customer.my_orders", roles=("customer",))

from . import routes  # noqa: E402,F401  (routes use bp)
