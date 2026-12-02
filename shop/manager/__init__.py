"""
Manager part of the site (week 13).
Manager account and dashboard - owner: Shointay Aigerim (routes.py)
Week 14 - the manager adds and edits products from the website (products.py)
"""
from flask import Blueprint

from ..nav import add_link

bp = Blueprint("manager", __name__, url_prefix="/manager")

add_link("Dashboard", "manager.dashboard", roles=("manager",))
add_link("Products", "manager.products", roles=("manager",))

from . import routes  # noqa: E402,F401
