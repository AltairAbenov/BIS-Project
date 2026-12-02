"""
PC builder / constructor (owner: Abenov Altair, week 14).

The customer picks one product for every slot (processor, motherboard, ...).
The rules come from the product features that are already in Product_Features,
so a product that a manager adds with the same feature names works here too.

check(build) is a pure function: dict {slot: product} in -> verdict out.
No Flask and no database inside, so it is easy to test and to explain.

Levels:
  error   - this PC cannot be built (does not fit / will not start)
  warning - it can be built, but something is missing or risky
"""
import math
import re

# slot -> (category in Products, label, icon)
SLOTS = {
    "cpu": ("Processors", "Processor", "cpu"),
    "motherboard": ("Motherboards", "Motherboard", "motherboard"),
    "ram": ("Memory", "Memory", "ram"),
    "gpu": ("Graphics cards", "Graphics card", "gpu"),
    "storage": ("Storage", "Drive", "storage"),
    "psu": ("Power supplies", "Power supply", "psu"),
    "case": ("Cases", "Case", "case"),
}
REQUIRED = ["cpu", "motherboard", "ram", "storage", "psu", "case"]   # a graphics card is optional
BASE_WATTS = 75        # motherboard, memory, drives, fans
HEADROOM = 1.3         # +30 % for the power supply
INTERNAL_DRIVES = ("NVMe", "SATA")

# ready builds: slot -> product name
PRESETS = {
    "office": ("Office", {
        "cpu": "Core i3-14100", "motherboard": "B760M DS3H DDR4", "ram": "Fury Beast 16 GB (2x8) 3200",
        "storage": "NV2 500 GB NVMe", "psu": "CV550 550 W Bronze", "case": "MasterBox Q300L"}),
    "gaming": ("Gaming 2K", {
        "cpu": "Ryzen 5 7600", "motherboard": "B650 Tomahawk WiFi", "ram": "Trident Z5 32 GB (2x16) 6000",
        "gpu": "GeForce RTX 4070 Super Gaming", "storage": "990 Pro 1 TB NVMe",
        "psu": "Focus GX-750 Gold", "case": "4000D Airflow"}),
    "top": ("Top 4K", {
        "cpu": "Ryzen 7 7800X3D", "motherboard": "B650 Tomahawk WiFi", "ram": "Dominator 64 GB (2x32) 6400",
        "gpu": "GeForce RTX 4080 Super Suprim", "storage": "WD Black SN770 2 TB",
        "psu": "RM1000x Gold", "case": "H5 Flow"}),
}


def number(text):
    """'125 W' -> 125, '300 mm' -> 300, None -> None."""
    m = re.search(r"\d+", text or "")
    return int(m.group()) if m else None


def specs(slot, features):
    """Turn the features of one product into the values the rules need."""
    f = dict(features)
    if slot == "cpu":
        return {"socket": f.get("Socket"), "tdp": number(f.get("TDP")) or 0,
                "igpu": f.get("Integrated graphics", "No") == "Yes"}
    if slot == "motherboard":
        return {"socket": f.get("Socket"), "ram_type": f.get("Memory type"), "form_factor": f.get("Form factor")}
    if slot == "ram":
        return {"ram_type": f.get("Memory type")}
    if slot == "gpu":
        return {"tdp": number(f.get("TDP")) or 0, "length": number(f.get("Length"))}
    if slot == "storage":
        return {"interface": f.get("Interface")}
    if slot == "psu":
        return {"wattage": number(f.get("Wattage"))}
    if slot == "case":
        sizes = [s.strip() for s in (f.get("Motherboard sizes") or "").split(",") if s.strip()]
        return {"form_factors": sizes, "max_gpu": number(f.get("Max GPU length"))}
    return {}


def estimated_watts(build):
    cpu, gpu = build.get("cpu"), build.get("gpu")
    if not cpu and not gpu:
        return 0
    return (cpu["specs"]["tdp"] if cpu else 0) + (gpu["specs"]["tdp"] if gpu else 0) + BASE_WATTS


def recommended_psu(build):
    """Round up to 50 W: 352 W -> 500 W."""
    w = estimated_watts(build)
    return int(math.ceil(w * HEADROOM / 50) * 50) if w else 0


def check(build):
    """build = {slot: {"name": ..., "specs": {...}}}. Returns the verdict for the page."""
    issues = []

    def add(level, slots, text, **values):
        issues.append({"level": level, "slots": slots, "text": text, "values": values})

    s = {slot: p["specs"] for slot, p in build.items() if p}
    cpu, mb, ram, gpu, storage, psu, case = (s.get(k) for k in SLOTS)

    if cpu and mb and cpu["socket"] and mb["socket"] and cpu["socket"] != mb["socket"]:
        add("error", ["cpu", "motherboard"],
            "Processor socket {cpu} does not fit a motherboard with socket {mb}.", cpu=cpu["socket"], mb=mb["socket"])
    if ram and mb and ram["ram_type"] and mb["ram_type"] and ram["ram_type"] != mb["ram_type"]:
        add("error", ["ram", "motherboard"],
            "The motherboard supports {mb}, but the memory is {ram}.", mb=mb["ram_type"], ram=ram["ram_type"])
    if mb and case and mb["form_factor"] and case["form_factors"] and mb["form_factor"] not in case["form_factors"]:
        add("error", ["motherboard", "case"],
            "A {mb} motherboard does not fit this case ({sizes}).", mb=mb["form_factor"], sizes=", ".join(case["form_factors"]))
    if gpu and case and gpu["length"] and case["max_gpu"] and gpu["length"] > case["max_gpu"]:
        add("error", ["gpu", "case"],
            "The graphics card is {gpu} mm long, the case fits only {case} mm.", gpu=gpu["length"], case=case["max_gpu"])
    if storage and storage["interface"] and storage["interface"] not in INTERNAL_DRIVES:
        add("error", ["storage"], "This drive is external ({iface}). Choose an NVMe or SATA drive.", iface=storage["interface"])

    need, rec = estimated_watts(build), recommended_psu(build)
    if psu and psu["wattage"] and need:
        if psu["wattage"] < need:
            add("error", ["psu"], "The {psu} W power supply is less than the PC needs (~{need} W). It will switch off.",
                psu=psu["wattage"], need=need)
        elif psu["wattage"] < rec:
            add("warning", ["psu"], "The {psu} W power supply is just enough. We recommend {rec} W or more.",
                psu=psu["wattage"], rec=rec)
    if cpu and not gpu and not cpu["igpu"]:
        add("error", ["cpu", "gpu"], "This processor has no integrated graphics: without a graphics card there is no picture.")

    missing = [slot for slot in REQUIRED if not build.get(slot)]
    for slot in missing:
        add("warning", [slot], "Not chosen yet: {part}.", part=SLOTS[slot][1])

    errors = any(i["level"] == "error" for i in issues)
    return {
        "ok": not errors,
        "complete": not missing,
        "can_order": not errors and not missing,
        "watts": need,
        "recommended_psu": rec,
        "psu_watts": psu["wattage"] if psu else 0,
        "issues": issues,
        "slot_state": {slot: slot_state(slot, build, issues) for slot in SLOTS},
    }


def slot_state(slot, build, issues):
    levels = {i["level"] for i in issues if slot in i["slots"] and build.get(slot)}
    if not build.get(slot):
        return "empty"
    return "error" if "error" in levels else "warning" if "warning" in levels else "ok"


def option_problem(slot, candidate, build):
    """Why this product would break the current build (shown in the picker), or None."""
    trial = dict(build)
    trial[slot] = candidate
    for issue in check(trial)["issues"]:
        if issue["level"] == "error" and slot in issue["slots"]:
            return issue
    return None
