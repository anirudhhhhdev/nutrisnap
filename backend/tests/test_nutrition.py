import pytest

from app.services.nutrition import bmr_mifflin, grams_for, meal_type_for_hour, nutrients_for, targets

FOOD = {"name": "Roti", "per100g": {"kcal": 280, "protein": 9, "carbs": 50, "fat": 4.5, "fibre": 6},
        "servings": [{"label": "1 roti", "grams": 40}, {"label": "gram", "grams": 1}]}


def test_mifflin_st_jeor_reference_values():
    # 10*70 + 6.25*175 - 5*25 + 5 = 1673.75
    assert bmr_mifflin("male", 70, 175, 25) == pytest.approx(1673.75)
    # 10*60 + 6.25*160 - 5*30 - 161 = 1289
    assert bmr_mifflin("female", 60, 160, 30) == pytest.approx(1289)


def test_targets_split_adds_up():
    t = targets({"sex": "male", "weight_kg": 70, "height_cm": 175, "age": 25, "activity": "moderate", "goal": "maintain"})
    assert t["breakdown"]["tdee"] == round(1673.75 * 1.55)
    assert t["kcal"] == 2590
    assert t["protein"] == 84  # 1.2 g/kg
    assert abs(t["protein"] * 4 + t["carbs"] * 4 + t["fat"] * 9 - t["kcal"]) < 10
    lose = targets({"sex": "female", "weight_kg": 50, "height_cm": 150, "age": 60, "activity": "sedentary", "goal": "lose"})
    # TDEE is 1,172 kcal: the 1,200 floor must not turn "lose" into a surplus, so the target is maintenance
    assert lose["breakdown"]["tdee"] == 1172
    assert lose["kcal"] == 1170 and lose["breakdown"]["floored"]


def test_portions():
    assert grams_for(FOOD, "1 roti", 3) == 120
    assert grams_for(FOOD, "gram", 55) == 55
    with pytest.raises(ValueError):
        grams_for(FOOD, "1 plate", 1)
    n = nutrients_for(FOOD, 80)
    assert n == {"kcal": 224.0, "protein": 7.2, "carbs": 40.0, "fat": 3.6, "fibre": 4.8, "sugar": None, "satfat": None}  # not known, not 0


@pytest.mark.parametrize("hour,meal", [(7, "breakfast"), (13, "lunch"), (17, "snacks"), (21, "dinner"), (2, "dinner")])
def test_meal_type_hint(hour, meal):
    assert meal_type_for_hour(hour) == meal


# --- B1: health-safety rules for targets -------------------------------------------------------
from app.services.nutrition import bmi, eligibility  # noqa: E402

ADULT = {"sex": "male", "weight_kg": 70, "height_cm": 175, "age": 25, "activity": "moderate", "goal": "lose"}


def test_bmi():
    assert bmi(70, 175) == pytest.approx(22.86, abs=0.01)


def test_under_18_gets_no_targets_at_all():
    for goal in ("lose", "maintain", "gain"):
        e = eligibility({**ADULT, "age": 16, "goal": goal})
        assert e["allowed_goals"] == [] and "under_18" in e["notices"]
        assert targets({**ADULT, "age": 16, "goal": goal}) is None


def test_low_bmi_cannot_choose_lose():
    thin = {**ADULT, "weight_kg": 30, "height_cm": 160}  # BMI 11.7
    e = eligibility(thin)
    assert "lose" not in e["allowed_goals"] and "low_bmi" in e["notices"]
    assert targets(thin) is None  # a "lose" target is never computed for this profile
    assert targets({**thin, "goal": "maintain"})["kcal"] > 0


def test_bmi_boundary():
    # 18.5 exactly is not underweight; just below is
    assert "lose" in eligibility({**ADULT, "weight_kg": 18.5 * 1.75 ** 2})["allowed_goals"]
    assert "lose" not in eligibility({**ADULT, "weight_kg": 18.4 * 1.75 ** 2})["allowed_goals"]


def test_log_only_profile_has_no_targets():
    p = {"targets_enabled": False}
    assert targets(p) is None
    assert eligibility(p)["allowed_goals"] == []


def test_prefer_not_to_say_uses_mean_of_mifflin_constants():
    # s = (5 + -161) / 2 = -78
    assert bmr_mifflin("unspecified", 70, 175, 25) == pytest.approx(1673.75 - 5 - 78)
    t = targets({**ADULT, "sex": "unspecified", "goal": "maintain"})
    assert "- 78" in t["breakdown"]["bmr_formula"]


def test_floor_never_raises_target_above_maintenance():
    # a small sedentary adult whose TDEE is below the 1200 floor: "lose" must not give a surplus
    tiny = {"sex": "female", "weight_kg": 45, "height_cm": 150, "age": 70, "activity": "sedentary", "goal": "lose"}
    t = targets(tiny)
    assert t["kcal"] <= t["breakdown"]["tdee"] + 5


def test_floors_still_apply():
    t = targets({"sex": "female", "weight_kg": 50, "height_cm": 150, "age": 30, "activity": "light", "goal": "lose"})
    assert t["kcal"] == 1200 and t["breakdown"]["floored"]
