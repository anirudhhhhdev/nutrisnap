import json

from app.config import get_settings
from app.foods import catalogue
from scripts.usda_verify import recipe_per100g


def test_catalogue_is_complete():
    foods = json.loads(get_settings().foods_file.read_text(encoding="utf-8"))["foods"]
    assert len(foods) >= 120
    must = ["roti", "paratha", "dal-tadka", "rajma", "chole", "paneer-butter-masala", "chicken-biryani", "masala-dosa",
            "idli", "medu-vada", "sambar", "poha", "upma", "pav-bhaji", "vada-pav", "samosa", "dhokla", "khichdi",
            "curd-rice", "gulab-jamun", "jalebi", "pizza", "burger", "pasta-red", "green-salad", "sushi",
            "french-fries", "boiled-egg", "oatmeal", "banana", "apple"]
    ids = {f["id"] for f in foods}
    assert not set(must) - ids
    for f in foods:
        n = f["per100g"]
        atwater = 4 * n["protein"] + 4 * n["carbs"] + 9 * n["fat"]
        assert abs(atwater - n["kcal"]) <= max(25, 0.15 * n["kcal"]), f["id"]
        assert any(s["label"] == "gram" for s in f["servings"])
        assert all(s["grams"] > 0 for s in f["servings"])


def _data(name):
    return json.loads((get_settings().foods_file.parent / name).read_text(encoding="utf-8"))


def test_every_food_has_a_source():
    mapping, book = _data("usda_mapping.json")["foods"], _data("recipes.json")
    for f in _data("foods.json")["foods"]:
        if f["source_type"] == "usda":
            m = mapping[f["id"]]
            assert f["verified"] and f["source_id"] == f"fdc:{m['fdc_id']}", f["id"]
            assert f["source_url"] == f"https://fdc.nal.usda.gov/food-details/{m['fdc_id']}/nutrients"
        else:
            r = book["recipes"][f["id"]]  # KeyError: neither a USDA record nor a recipe
            assert f["source_type"] == "recipe" and not f["verified"] and f["source_url"] is None
            assert f["source_id"] == f"recipe:{f['id']}" and set(r["ingredients_g"]) <= set(book["ingredients"])
        named = mapping.get(f["id"], {}).get("portions", {})
        assert {s["label"] for s in f["servings"] if s.get("source") == "usda"} == set(named), f["id"]


def test_recipe_arithmetic():
    records = {"1": {"per100g": {"kcal": 300, "protein": 20, "carbs": 60, "fat": 1, "fibre": 20, "satfat": 0.2}},
               "2": {"per100g": {"kcal": 900, "protein": 0, "carbs": 0, "fat": 100, "satfat": 10}}}
    got = recipe_per100g({"cooked_weight_g": 400, "ingredients_g": {"beans": 100, "oil": 10}},
                         {"beans": {"fdc_id": 1}, "oil": {"fdc_id": 2}}, records)
    assert got == {"kcal": 97.5, "protein": 5.0, "carbs": 15.0, "fat": 2.8, "fibre": 5.0,
                   "sugar": None, "satfat": 0.3}   # beans without a sugar value: not known. Oil has no carbs, so no fibre


def test_search_prefix_alias_and_text(client):
    r = client.get("/api/foods", params={"q": "pane"}).json()
    names = [f["name"] for f in r["items"]]
    assert names and all("paneer" in n.lower() for n in names[:3])
    # alias match: golgappa -> Pani Puri
    assert client.get("/api/foods", params={"q": "golgappa"}).json()["items"][0]["id"] == "pani-puri"
    # multi-word text search
    ids = [f["id"] for f in client.get("/api/foods", params={"q": "chicken curry"}).json()["items"]]
    assert "chicken-curry" in ids[:3]


def test_list_pagination_and_detail(client):
    a = client.get("/api/foods", params={"limit": 5}).json()
    b = client.get("/api/foods", params={"limit": 5, "skip": 5}).json()
    assert len(a["items"]) == 5 and a["total"] >= 120
    assert not {f["id"] for f in a["items"]} & {f["id"] for f in b["items"]}
    d = client.get("/api/foods/idli").json()
    assert d["verified"] is True and d["source_id"] == "fdc:2708346"
    assert client.get("/api/foods/poha").json()["source_type"] == "recipe"
    assert d["servings"][0]["label"] == "1 idli"
    r = client.get("/api/foods/not-a-food")
    assert r.status_code == 404 and r.json()["code"] == "not_found"


def test_foods_meta(client):
    m = client.get("/api/foods/meta").json()
    assert m["total"] >= 120 and 0 < m["verified"] < m["total"]
    assert m["indian_verified"] <= m["indian_total"] and m["verified"] + m["from_recipe"] == m["total"]
    assert 0 < m["servings_verified"] < m["servings_total"]


def test_sugar_and_saturated_fat_fit_inside_carbs_and_fat():
    for f in catalogue():
        n = f["per100g"]
        assert n["satfat"] is not None and n["satfat"] <= n["fat"] + 0.2, f["id"]
        assert n["sugar"] is None or n["sugar"] <= n["carbs"] + 0.3, f["id"]   # milk: USDA measures 5.05 g sugar, 4.8 g carbs
        assert f["source_type"] == "recipe" or None not in n.values(), f["id"]   # USDA has every value for its foods


def test_paneer_has_no_more_carbohydrate_than_a_fresh_cheese_can():
    """USDA's paneer record says 22.5 g per 100 g; milk has 4.8 g and most of it leaves with the whey."""
    paneer = next(f for f in catalogue() if f["id"] == "paneer")
    assert paneer["per100g"]["carbs"] < 5 and paneer["verified"] is False
