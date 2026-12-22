#!/usr/bin/env python3
"""Download the Google Sheet tabs and save them as menu.json (used as fallback by the website)."""
import csv, io, json, sys, urllib.parse, urllib.request, datetime, pathlib

SHEET_ID = "1wFG8QbyTU3FbbpjSoPQS5zI1LC61aLTNDKVOEe6ho40"
TABS = {"menu": "Menu", "settings": "Settings", "allergens": "Allergens_Ref", "categories": "Categories"}
OUT = pathlib.Path("menu.json")
REQUIRED_MENU_COLUMNS = ["ID", "Category", "Meal_DE", "Price"]


def fetch_rows(tab):
    url = "https://docs.google.com/spreadsheets/d/%s/gviz/tq?tqx=out:csv&sheet=%s" % (SHEET_ID, urllib.parse.quote(tab))
    req = urllib.request.Request(url, headers={"User-Agent": "menu-sync"})
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8")
    return list(csv.reader(io.StringIO(text)))


def to_objects(rows):
    if not rows:
        return []
    head = [h.strip() for h in rows[0]]
    out = []
    for r in rows[1:]:
        o = {h: (r[i].strip() if i < len(r) else "") for i, h in enumerate(head) if h}
        if any(o.values()):
            out.append(o)
    return out


def build(rows_by_tab):
    menu = [m for m in to_objects(rows_by_tab["menu"]) if m.get("ID") and m.get("Meal_DE")]
    settings = {}
    for row in rows_by_tab["settings"]:
        if row and row[0].strip() and row[0].strip() != "Setting":
            settings[row[0].strip()] = (row[1].strip() if len(row) > 1 else "")
    allergens = [a for a in to_objects(rows_by_tab["allergens"]) if a.get("Code")]
    categories = [c for c in to_objects(rows_by_tab["categories"]) if c.get("Category")]
    return {"menu": menu, "categories": categories, "allergens": allergens, "settings": settings}


def check(data):
    """Refuse obviously broken data so a sheet mistake cannot wipe the live menu."""
    if len(data["menu"]) < 1:
        return "no dishes found"
    for col in REQUIRED_MENU_COLUMNS:
        if col not in data["menu"][0]:
            return "menu column missing: " + col
    if not all(m.get("Price") for m in data["menu"]):
        return "a dish has no price"
    if len(data["allergens"]) < 14:
        return "allergen table incomplete (%d rows)" % len(data["allergens"])
    if len(data["categories"]) < 1:
        return "no categories found"
    if not data["settings"]:
        return "no settings found"
    return None


def main():
    rows = {k: fetch_rows(v) for k, v in TABS.items()}
    data = build(rows)
    problem = check(data)
    if problem:
        print("NOT saving menu.json: " + problem)
        sys.exit(1)
    if OUT.exists():
        old = json.loads(OUT.read_text(encoding="utf-8"))
        old.pop("updated", None)
        if old == data:
            print("No changes.")
            return
    data["updated"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("menu.json updated: %d dishes" % len(data["menu"]))


if __name__ == "__main__":
    main()
