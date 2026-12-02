"""
Categories of the catalog and how they look (owner: Abenov Altair, week 14 - new front).

The category is a normal text column in Products (week 9). This file only adds
what the new design needs: an icon, a group on the main page and the "main
feature" printed on the product picture when there is no photo.
"""

# category -> (icon name in _ui.html, group)
CATEGORIES = {
    "Computers": ("pc", "workplace"),
    "Laptops": ("laptop", "workplace"),
    "Displays": ("monitor", "workplace"),
    "Accessories": ("peripheral", "workplace"),
    "Printers": ("printer", "workplace"),
    "Network": ("switch", "infra"),
    "UPS": ("ups", "infra"),
    "Processors": ("cpu", "parts"),
    "Motherboards": ("motherboard", "parts"),
    "Memory": ("ram", "parts"),
    "Graphics cards": ("gpu", "parts"),
    "Storage": ("storage", "parts"),
    "Power supplies": ("psu", "parts"),
    "Cases": ("case", "parts"),
    "Software": ("software", "soft"),
    "Services": ("service", "soft"),
}

GROUPS = [
    ("workplace", "Workplaces", "pc"),
    ("infra", "Network and power", "switch"),
    ("parts", "PC parts", "cpu"),
    ("soft", "Software and services", "service"),
]

# the feature printed in the corner of the picture, e.g. "AM5" or "16 GB"
HERO_FEATURE = {
    "Processors": "Socket", "Memory": "Capacity", "Graphics cards": "Video memory",
    "Power supplies": "Wattage", "Displays": "Refresh rate", "Storage": "Capacity",
    "Network": "Ports", "UPS": "Power", "Motherboards": "Form factor",
}

# no courier and no wholesale discount for these (keys by email, work on site)
DIGITAL = ("Software", "Services")


def icon_for(category):
    return CATEGORIES.get(category, ("box", None))[0]


def grouped(counts):
    """[(group label, icon, [(category, count), ...]), ...] for the side menu and the main page.
    A category that a manager adds later (not in CATEGORIES) goes to the last group."""
    result = []
    known = set(CATEGORIES)
    for key, label, icon in GROUPS:
        cats = [(c, counts[c]) for c, (_, g) in CATEGORIES.items() if g == key and c in counts]
        if key == "soft":
            cats += [(c, n) for c, n in sorted(counts.items()) if c not in known]
        if cats:
            result.append((label, icon, cats))
    return result


def features_for(db, product_ids):
    """{product_id: [(name, value), ...]} for many products with ONE query."""
    if not product_ids:
        return {}
    marks = ",".join("?" * len(product_ids))
    result = {pid: [] for pid in product_ids}
    for row in db.execute(
        f"SELECT product_id, feature_name, feature_value FROM Product_Features "
        f"WHERE product_id IN ({marks}) ORDER BY feature_id", list(product_ids),
    ):
        result[row[0]].append((row[1], row[2]))
    return result


def hero_value(category, features):
    name = HERO_FEATURE.get(category)
    return next((v for n, v in features if n == name), None)


def chips(features, limit=3):
    """Short characteristics under the product name (without the warranty)."""
    return [v for n, v in features if n not in ("Warranty", "Delivery")][:limit]
