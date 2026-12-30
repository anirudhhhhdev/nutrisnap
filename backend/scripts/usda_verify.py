"""Fill foods.json from USDA FoodData Central bulk downloads.

    python -m scripts.usda_verify            # download (cached), extract, update data/foods.json
    python -m scripts.usda_verify --check    # only report differences, don't write

Source: https://fdc.nal.usda.gov/download-datasets (public domain, U.S. Government work).
  * FNDDS / Survey foods, release 2024-10-31 (includes many Indian dishes: dal, idli, dosa, biryani...)
  * SR Legacy, release 2018-04

Every food gets one of two sources, recorded in `source_type`:
  * "usda": data/usda_mapping.json names a USDA record of the same food (matched by hand, by reading
    the description). Energy, protein, carbohydrate, fat, fibre, total
    sugars and saturated fat per 100 g are copied from it.
  * "recipe": data/recipes.json lists raw ingredients and the cooked weight. Per 100 g = the sum of the
    ingredients' USDA values / cooked weight. The ingredient values are sourced, the recipe is a choice,
    so these foods stay `verified: false` and the app shows them as approximate.
    When USDA has no value for an ingredient (for example the sugar in toor dal), the dish's value is
    null, "not known", unless the ingredient could add at most 0.5 g per 100 g of the dish.
The old hand-written estimate is kept in `estimate_per100g` so the difference stays visible. A serving
weight is copied from the USDA portion table where the mapping names one (`"source": "usda"`);
the other serving weights are estimates.

The DEMO_KEY REST API was rate-limited to 10 requests/hour here, so the bulk CSVs are used
instead; they contain the same fdcIds as the API.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
DATA = BASE / "data"
CACHE = DATA / "usda_cache"
DATASETS = {
    "fndds": "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_survey_food_csv_2024-10-31.zip",
    "sr": "https://fdc.nal.usda.gov/fdc-datasets/FoodData_Central_sr_legacy_food_csv_2018-04.zip",
}
# FNDDS files use legacy nutrient numbers, SR Legacy uses FDC nutrient ids
NUTRIENTS = {"1008": "kcal", "208": "kcal", "1003": "protein", "203": "protein", "1005": "carbs", "205": "carbs",
             "1004": "fat", "204": "fat", "1079": "fibre", "291": "fibre", "2000": "sugar", "269": "sugar",
             "1258": "satfat", "606": "satfat"}
# sugar and fibre are part of the carbohydrate, saturated fat is part of the fat
PART_OF = {"fibre": "carbs", "sugar": "carbs", "satfat": "fat"}
NEGLIGIBLE_G = 0.5   # per 100 g of the finished dish
RECIPE_SOURCE = "Calculated from a typical recipe using USDA values for each ingredient"
KEYS = ("kcal", "protein", "carbs", "fat", "fibre", "sugar", "satfat")


def download(name: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    dest = CACHE / Path(DATASETS[name]).name
    if not dest.exists():
        print(f"downloading {DATASETS[name]}")
        req = urllib.request.Request(DATASETS[name], headers={"User-Agent": "Mozilla/5.0 (dataset download)"})
        with urllib.request.urlopen(req, timeout=120) as r:
            dest.write_bytes(r.read())
    return dest


def extract(zip_path: Path, wanted: set[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    with zipfile.ZipFile(zip_path) as z:
        names = {Path(n).name: n for n in z.namelist()}
        with z.open(names["food.csv"]) as f:
            for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                if row["fdc_id"] in wanted:
                    out[row["fdc_id"]] = {"description": row["description"], "per100g": {}}
        with z.open(names["food_nutrient.csv"]) as f:
            for row in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                if row["fdc_id"] in out and row["nutrient_id"] in NUTRIENTS:
                    out[row["fdc_id"]]["per100g"][NUTRIENTS[row["nutrient_id"]]] = round(float(row["amount"]), 2)
    return out


def portions(path: Path, wanted: set[str]) -> dict[str, dict[str, float]]:
    """fdc_id -> {portion description: grams}"""
    out: dict[str, dict[str, float]] = {}
    with zipfile.ZipFile(path) as z:
        name = next(n for n in z.namelist() if Path(n).name == "food_portion.csv")
        with z.open(name) as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")):
                if r["fdc_id"] in wanted:
                    label = r["portion_description"] or f"{r['amount']} {r['modifier']}"
                    out.setdefault(r["fdc_id"], {})[" ".join(label.split())] = float(r["gram_weight"])
    return out


def recipe_per100g(recipe: dict, ingredients: dict, records: dict) -> dict:
    total = dict.fromkeys(KEYS, 0.0)
    unknown = dict.fromkeys(KEYS, 0.0)   # the most that ingredients without a value could add
    for name, grams in recipe["ingredients_g"].items():
        values = records[str(ingredients[name]["fdc_id"])]["per100g"]
        for k in KEYS:
            if k in values:
                total[k] += grams * values[k] / 100
            else:
                unknown[k] += grams * values[PART_OF[k]] / 100
    per100 = 100 / recipe["cooked_weight_g"]
    return {k: None if unknown[k] * per100 > NEGLIGIBLE_G else round(v * per100, 1) for k, v in total.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    mapping = json.loads((DATA / "usda_mapping.json").read_text(encoding="utf-8"))["foods"]
    book = json.loads((DATA / "recipes.json").read_text(encoding="utf-8"))
    expected = {str(m["fdc_id"]): m["usda_description"] for m in (*mapping.values(), *book["ingredients"].values())}
    records: dict[str, dict] = {}
    weights: dict[str, dict[str, float]] = {}
    for name in DATASETS:
        path = download(name)
        records.update(extract(path, set(expected)))
        weights.update(portions(path, set(expected)))
    wrong = [f"{i}: {d!r}" for i, d in expected.items() if records.get(i, {}).get("description") != d]
    if wrong:
        print("USDA record missing or not the expected food:", *wrong, sep="\n  ")
        return 1

    doc = json.loads((DATA / "foods.json").read_text(encoding="utf-8"))
    diffs: dict[str, list] = {"usda": [], "recipe": []}
    for food in doc["foods"]:
        fid = food["id"]
        m = mapping.get(fid)
        old = food.get("estimate_per100g") or (None if food.get("source_type") else food["per100g"])
        food.pop("source_note", None)
        if m:
            p = records[str(m["fdc_id"])]["per100g"]
            food.update({
                "per100g": {k: round(p[k], 1) if k in p else None for k in KEYS}, "verified": True, "source_type": "usda",
                "source": f"USDA FoodData Central - {m['dataset']}: \"{m['usda_description']}\"",
                "source_id": f"fdc:{m['fdc_id']}",
                "source_url": f"https://fdc.nal.usda.gov/food-details/{m['fdc_id']}/nutrients",
            })
            if m.get("note"):
                food["source_note"] = m["note"]
        elif fid in book["recipes"]:
            r = book["recipes"][fid]
            parts = ", ".join(f"{k.replace('-', ' ')} {g:g} g" for k, g in r["ingredients_g"].items())
            food.update({
                "per100g": recipe_per100g(r, book["ingredients"], records),
                "verified": False, "source_type": "recipe", "source": RECIPE_SOURCE,
                "source_id": f"recipe:{fid}", "source_url": None,
                "source_note": r.get("note") or f"{parts} (raw) → {r['cooked_weight_g']} g cooked",
            })
        else:
            print(f"no source for {fid}: add it to usda_mapping.json or recipes.json")
            return 1
        if old:
            food["estimate_per100g"] = old
            diffs[food["source_type"]].append((fid, old["kcal"], food["per100g"]["kcal"]))
        named = (m or {}).get("portions", {})
        for s in food["servings"]:
            s.pop("source", None)
            if s["label"] in named:
                label, count = named[s["label"]]
                s["grams"] = round(weights[str(m["fdc_id"])][label] * count, 1)
                s["source"] = "usda"
        n = sum("source" in s for s in food["servings"])
        food["servings_source"] = "estimate" if n == 0 else "usda" if n == len(food["servings"]) - 1 else "mixed"

    foods = doc["foods"]
    servings = [s for f in foods for s in f["servings"] if s["label"] != "gram"]
    report = {"foods": len(foods), "from_usda_record": sum(f["source_type"] == "usda" for f in foods),
              "from_recipe": sum(f["source_type"] == "recipe" for f in foods),
              "serving_weights": len(servings), "serving_weights_from_usda": sum("source" in s for s in servings)}
    for kind, rows in diffs.items():
        rel = sorted(abs(new - old) / max(new, 1) for _, old, new in rows)
        rows.sort(key=lambda d: -abs(d[2] - d[1]))
        report[f"old_estimates_vs_{kind}"] = {
            "foods": len(rows), "median_relative_kcal_difference": round(rel[len(rel) // 2], 3),
            "largest_differences": [{"food": f, "old_kcal": o, "new_kcal": n} for f, o, n in rows[:15]]}
    report["values_not_known"] = {k: [f["id"] for f in foods if f["per100g"][k] is None] for k in KEYS}
    print(json.dumps(report, indent=1))
    doc["note"] = (f"{report['from_usda_record']} foods have per-100 g values copied from USDA FoodData Central "
                   f"(verified: true); {report['from_recipe']} are calculated from data/recipes.json with USDA "
                   "ingredient values. Serving weights are estimates unless marked source: usda.")
    if not args.check:
        (DATA / "foods.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        (DATA / "usda_verification.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print("wrote data/foods.json and data/usda_verification.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
