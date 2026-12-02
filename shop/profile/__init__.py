"""
Profile (owner: Yeleussizova Zhannur).
Week 13: every staff member can open their own profile; the shop summary is shown to managers.
Week 14 - upgrade: a profile for customers too (/account), profile photos, numbers for every role,
the photo in the header of the site.
"""
from flask import Blueprint, session

from ..nav import add_link

bp = Blueprint("profile", __name__)

add_link("My profile", "profile.view", roles=("manager", "courier", "admin"))
add_link("My account", "profile.account", roles=("customer",))


@bp.app_context_processor
def header_avatar():
    """The photo for the header (base.html): {{ user_avatar }} or None."""
    role = session.get("role")
    if role not in ("customer", "manager", "courier", "admin"):
        return {"user_avatar": None}
    from ..db import get_db
    from .profile import avatar_of
    user_id = session.get("customer_id") if role == "customer" else session.get("staff_id")
    return {"user_avatar": avatar_of(get_db(), role, user_id)}


from . import routes  # noqa: E402,F401
