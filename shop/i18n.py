"""
Language switch: English / Russian (owner: Abenov Altair, week 14 - new front).

How it works
- The site is written in English. Every text in a template goes through _():
      {{ _("Log in") }}   {{ _("Order #{id}", id=order['order_id']) }}
- For Russian, _() looks the English text up in shop/translations/*.ru.json.
  Every part of the site has its own file (customer.ru.json, payments.ru.json, ...),
  so two branches never edit the same translation file.
- Messages made in Python (flash, errors) stay in English in the code.
  The template shows them with _(message); a key with {placeholders}, e.g.
      "Order #{id} is placed. You can pay for it now."
  also matches "Order #12 is placed. You can pay for it now." and keeps 12.
  So the shop logic of weeks 9-13 did not change at all.
- The chosen language is kept in the cookie "lang" (1 year). It is not in the
  session, because the session is cleared on every log in / log out.
- A text without a translation is shown in English, the page never breaks.
"""
import glob
import json
import os
import re
from urllib.parse import urlparse

from flask import Blueprint, current_app, g, redirect, request

bp = Blueprint("i18n", __name__)

LANGS = {"en": "English", "ru": "Русский"}
DEFAULT = "en"
COOKIE = "lang"
FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "translations")
PLACEHOLDER = re.compile(r"\{(\w+)\}")

_exact = {}      # {"ru": {"Log in": "Войти", ...}}
_patterns = {}   # {"ru": [(compiled regex, english key, russian text), ...]}


def load(lang):
    """Read every <part>.<lang>.json file once."""
    if lang in _exact:
        return
    exact, patterns = {}, []
    for path in sorted(glob.glob(os.path.join(FOLDER, f"*.{lang}.json"))):
        with open(path, encoding="utf-8") as f:
            exact.update(json.load(f))
    for key, value in exact.items():
        if PLACEHOLDER.search(key):
            regex = "^" + PLACEHOLDER.sub(lambda m: f"(?P<{m.group(1)}>.+?)", re.escape(key).replace(r"\{", "{").replace(r"\}", "}")) + "$"
            patterns.append((re.compile(regex, re.S), key, value))
    # the most specific key first: more fixed text = less chance of a wrong match
    patterns.sort(key=lambda p: -len(PLACEHOLDER.sub("", p[1])))
    _exact[lang], _patterns[lang] = exact, patterns


def current_lang():
    if "lang" not in g:
        lang = request.cookies.get(COOKIE, DEFAULT) if request else DEFAULT
        g.lang = lang if lang in LANGS else DEFAULT
    return g.lang


def _format(text, values):
    return PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), m.group(0))), text)


def translate(text, **values):
    """_("Order #{id}", id=5) -> "Order #5" or "Заказ №5"."""
    if text is None:
        return ""
    text = str(text)
    lang = current_lang()
    if lang == DEFAULT:
        return _format(text, values) if values else text
    load(lang)
    found = _exact[lang].get(text)
    if found is not None:
        return _format(found, values) if values else found
    if values:
        return _format(text, values)
    # a ready message from Python, e.g. "Order #12 is cancelled. 2 item(s) went back ..."
    for regex, _key, value in _patterns[lang]:
        m = regex.match(text)
        if m:
            parts = {k: translate(v) for k, v in m.groupdict().items()}
            return _format(value, parts)
    return text


@bp.app_context_processor
def inject():
    return {"_": translate, "lang": current_lang(), "langs": LANGS}


@bp.app_template_filter("tr")
def tr_filter(text):
    """{{ product['category']|tr }} - texts from the database (categories, feature names)."""
    return translate(text)


@bp.route("/lang/<code>")
def switch(code):
    """EN | RU buttons in the header. Goes back to the same page."""
    back = request.referrer or "/"
    parsed = urlparse(back)
    if parsed.netloc and parsed.netloc != request.host:   # never redirect to another site
        back = "/"
    response = redirect(back)
    if code in LANGS:
        response.set_cookie(COOKIE, code, max_age=365 * 24 * 3600, samesite="Lax", httponly=True)
    return response


def reload_translations():
    """Used by the tests after a translation file changes."""
    _exact.clear()
    _patterns.clear()
    current_app.logger.debug("translations reloaded")
