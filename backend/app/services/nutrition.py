"""Pure nutrition maths (no I/O) - easy to unit test and to explain."""
from __future__ import annotations

NUTRIENTS = ("kcal", "protein", "carbs", "fat", "fibre")   # these have a daily target
EXTRA = ("sugar", "satfat")   # shown without a target: total sugars and saturated fat
ALL_NUTRIENTS = NUTRIENTS + EXTRA

ACTIVITY = {
    "sedentary": (1.2, "desk job, little exercise"),
    "light": (1.375, "exercise 1-3 days/week"),
    "moderate": (1.55, "exercise 3-5 days/week"),
    "active": (1.725, "exercise 6-7 days/week"),
    "very_active": (1.9, "physical job or twice-a-day training"),
}
GOAL_DELTA = {"lose": -500, "maintain": 0, "gain": 300}
PROTEIN_G_PER_KG = {"lose": 1.6, "maintain": 1.2, "gain": 1.6}
FAT_SHARE = 0.25
# Calorie floors for a "lose" goal. "unspecified" uses the higher, more cautious floor.
MIN_KCAL = {"male": 1500, "female": 1200, "unspecified": 1500}
# Mifflin-St Jeor sex constant. "Prefer not to say" uses the mean of the two published constants.
SEX_CONSTANT = {"male": 5, "female": -161, "unspecified": (5 - 161) / 2}
ADULT_AGE = 18        # Mifflin-St Jeor was derived from adults (19-78 y); no targets for minors
UNDERWEIGHT_BMI = 18.5  # WHO cut-off; below it we never offer weight loss


# Rule of thumb, not a measurement: a "small" serving is 25% lighter and a "large" one 25% heavier than
# the listed serving. The UI shows the same +-25% as a range, because serving weights are estimates.
SIZE_FACTOR = {"small": 0.75, "medium": 1.0, "large": 1.25}


def grams_for(food: dict, serving_label: str, quantity: float) -> float | None:
    """None only for a custom food whose serving weight the user doesn't know."""
    if serving_label == "gram" and food.get("per100g"):
        return round(quantity, 1)
    for s in food["servings"]:
        if s["label"] == serving_label:
            return None if s["grams"] is None else round(s["grams"] * quantity, 1)
    raise ValueError(f"'{serving_label}' is not a serving size for {food['name']}")


def nutrients_for(food: dict, grams: float) -> dict:
    """A value nobody knows stays None. It must never turn into 0."""
    per100g = food["per100g"]
    return {k: None if per100g.get(k) is None else round(per100g[k] * grams / 100.0, 1) for k in ALL_NUTRIENTS}


def portion_nutrients(food: dict, serving_label: str, quantity: float, size: str = "medium") -> dict:
    """Nutrients for a portion. A custom food's own serving uses the numbers the user typed; a value
    they left out stays None rather than being guessed."""
    if serving_label != "gram":
        quantity = quantity * SIZE_FACTOR[size]
    if food.get("custom") and serving_label != "gram":
        own = food["per_serving"]
        return {k: None if own.get(k) is None else round(own[k] * quantity, 1) for k in ALL_NUTRIENTS}
    return nutrients_for(food, grams_for(food, serving_label, quantity))


def bmr_mifflin(sex: str, weight_kg: float, height_cm: float, age: int) -> float:
    """Mifflin-St Jeor (1990): 10W + 6.25H - 5A + s, s = +5 (male) / -161 (female) / -78 (unspecified)."""
    return 10 * weight_kg + 6.25 * height_cm - 5 * age + SEX_CONSTANT[sex]


def bmi(weight_kg: float, height_cm: float) -> float:
    return weight_kg / (height_cm / 100) ** 2


def eligibility(profile: dict) -> dict:
    """Which goals this profile may choose, and why some are not offered.

    - targets switched off: no goals, logging only
    - under 18: no calorie targets at all (the formula is for adults; talk to a parent or doctor)
    - BMI under 18.5: no weight-loss goal
    """
    if not profile.get("targets_enabled", True):
        return {"allowed_goals": [], "notices": ["log_only"], "bmi": None}
    notices: list[str] = []
    b = round(bmi(profile["weight_kg"], profile["height_cm"]), 1)
    if profile["age"] < ADULT_AGE:
        return {"allowed_goals": [], "notices": ["under_18"], "bmi": b}
    allowed = list(GOAL_DELTA)
    if b < UNDERWEIGHT_BMI:
        allowed.remove("lose")
        notices.append("low_bmi")
    return {"allowed_goals": allowed, "notices": notices, "bmi": b}


def targets(profile: dict) -> dict | None:
    """Daily targets, or None when the profile may not have them (see `eligibility`)."""
    if profile.get("goal") not in eligibility(profile)["allowed_goals"]:
        return None
    sex, w, h, a = profile["sex"], profile["weight_kg"], profile["height_cm"], profile["age"]
    goal, activity = profile["goal"], profile["activity"]
    bmr = bmr_mifflin(sex, w, h, a)
    factor = ACTIVITY[activity][0]
    tdee = bmr * factor
    # The floor stops a deficit going too low, but never lifts the target above maintenance.
    kcal = max(tdee + GOAL_DELTA[goal], min(MIN_KCAL[sex], tdee))
    kcal = round(kcal / 10) * 10
    protein = round(PROTEIN_G_PER_KG[goal] * w)
    fat = round(kcal * FAT_SHARE / 9)
    carbs = max(0, round((kcal - protein * 4 - fat * 9) / 4))
    fibre = round(kcal / 1000 * 14)
    c = SEX_CONSTANT[sex]
    s = f"+ {c:g}" if c >= 0 else f"- {-c:g}"
    return {
        "kcal": kcal, "protein": protein, "carbs": carbs, "fat": fat, "fibre": fibre,
        "breakdown": {
            "bmr": round(bmr), "activity_factor": factor, "tdee": round(tdee),
            "goal_adjustment": GOAL_DELTA[goal], "floored": kcal > round(tdee + GOAL_DELTA[goal]) + 5,
            "bmr_formula": f"10 x {w:g} kg + 6.25 x {h:g} cm - 5 x {a} y {s} = {round(bmr)} kcal",
            "tdee_formula": f"{round(bmr)} x {factor} ({activity.replace('_', ' ')}) = {round(tdee)} kcal",
            "protein_rule": f"{PROTEIN_G_PER_KG[goal]} g per kg body weight",
            "fat_rule": f"{int(FAT_SHARE * 100)}% of calories",
            "carbs_rule": "remaining calories",
            "fibre_rule": "14 g per 1000 kcal",
        },
    }


def meal_type_for_hour(hour: int) -> str:
    if 5 <= hour < 11:
        return "breakfast"
    if 11 <= hour < 16:
        return "lunch"
    if 16 <= hour < 19:
        return "snacks"
    return "dinner"
