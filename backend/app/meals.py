from collections import Counter
from datetime import UTC, datetime
from datetime import date as Date

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, HTTPException, Query, Response

from .custom_foods import resolve_food
from .db import get_db
from .demo import is_demo, writer
from .foods import by_id
from .schemas import MealIn, MealPatch
from .security import current_user
from .services.nutrition import ALL_NUTRIENTS, SIZE_FACTOR, grams_for, portion_nutrients

router = APIRouter(prefix="/api/meals", tags=["meals"])
MEAL_ORDER = ["breakfast", "lunch", "snacks", "dinner"]


def oid(value: str, what: str = "meal") -> ObjectId:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        raise HTTPException(404, f"No such {what}")


def photo_id_out(m: dict) -> str | None:
    """Photos are deleted 24 hours after upload, so don't point the UI at one that is gone."""
    exp = m.get("photo_expires_at")
    return str(m["photo_id"]) if m.get("photo_id") and (exp is None or exp > datetime.now(UTC)) else None


def meal_out(m: dict) -> dict:
    # custom foods are stored inside the meal, so a meal still works after the food is deleted
    food = m.get("custom_food") or by_id().get(m["food_id"]) or {}
    return {
        "id": str(m["_id"]), "date": m["date"], "meal_type": m["meal_type"],
        "food_id": m["food_id"], "food_name": m["food_name"],
        "serving_label": m["serving_label"], "quantity": m["quantity"], "size": m.get("size", "medium"), "grams": m["grams"],
        "nutrients": m["nutrients"], "photo_id": photo_id_out(m),
        "servings": food.get("servings", []),
        "nutrition_verified": bool(food.get("verified")),
        "custom_food": m.get("custom_food"),
        "created_at": m["created_at"].isoformat(),
    }


def computed_fields(food: dict, serving_label: str, quantity: float, size: str = "medium") -> dict:
    if serving_label == "gram":
        size = "medium"  # weighed in grams: a size makes no sense
    try:
        grams = grams_for(food, serving_label, quantity * SIZE_FACTOR[size])
    except ValueError as e:
        raise HTTPException(422, str(e))
    if grams is not None and grams > 3000:
        raise HTTPException(422, "That portion is over 3 kg - check the quantity")
    if quantity > 100 and serving_label != "gram":
        raise HTTPException(422, "That's more than 100 servings - check the quantity")
    return {"food_id": food["id"], "food_name": food["name"], "serving_label": serving_label,
            "quantity": quantity, "size": size, "grams": grams,
            "nutrients": portion_nutrients(food, serving_label, quantity, size),
            "custom_food": food if food.get("custom") else None}


async def record_correction(user: dict, photo: dict, food_id: str) -> None:
    """Store (embedding, label) when the user picked something other than our top guess.
    Not for the shared demo account, and not for custom foods (the model has no such label)."""
    if is_demo(user) or food_id not in by_id():
        return
    db, user_id = get_db(), user["_id"]
    if photo.get("top") and photo["top"][0] == food_id:
        await db.corrections.delete_one({"user_id": user_id, "photo_id": photo["_id"]})
        return
    await db.corrections.update_one(
        {"user_id": user_id, "photo_id": photo["_id"]},
        {"$set": {"food_id": food_id, "embedding": photo["embedding"], "predicted": (photo.get("top") or [None])[0],
                  "created_at": datetime.now(UTC)}},
        upsert=True)


@router.post("", status_code=201)
async def create_meal(body: MealIn, user: dict = Depends(writer)):
    db = get_db()
    doc = {"user_id": user["_id"], "date": body.date.isoformat(), "meal_type": body.meal_type,
           **computed_fields(await resolve_food(body.food_id, user), body.serving_label, body.quantity, body.size),
           "source": "search", "created_at": datetime.now(UTC)}
    if body.photo_id:
        pid = oid(body.photo_id, "photo")
        photo = await db.photos.find_one({"_id": pid, "user_id": user["_id"]}, {"thumb": 0})
        if not photo:
            raise HTTPException(404, "Photo not found or expired - snap it again")
        doc["photo_id"] = pid
        doc["source"] = "photo"
        doc["predicted"] = (photo.get("top") or [None])[0]
        doc["photo_expires_at"] = photo.get("expires_at")
        await record_correction(user, photo, body.food_id)
    res = await db.meals.insert_one(doc)
    doc["_id"] = res.inserted_id
    return meal_out(doc)


@router.get("")
async def meals_for_day(date: Date, user: dict = Depends(current_user)):
    db = get_db()
    d = date.isoformat()
    meals = await db.meals.find({"user_id": user["_id"], "date": d}).sort("created_at", 1).to_list(200)
    group = {"_id": "$meal_type", **{k: {"$sum": f"$nutrients.{k}"} for k in ALL_NUTRIENTS}}
    rows = await db.meals.aggregate([{"$match": {"user_id": user["_id"], "date": d}}, {"$group": group}]).to_list(10)
    by_type = {r["_id"]: {k: round(r[k], 1) for k in ALL_NUTRIENTS} for r in rows}
    totals = {k: round(sum(v[k] for v in by_type.values()), 1) for k in ALL_NUTRIENTS}
    return {
        "date": d,
        "groups": [{"meal_type": t, "totals": by_type.get(t, {k: 0 for k in ALL_NUTRIENTS}),
                    "items": [meal_out(m) for m in meals if m["meal_type"] == t]} for t in MEAL_ORDER],
        "totals": totals,
        # how many of the day's meals have no value for a nutrient, so a total is never shown as complete when it isn't
        "not_known": {k: sum(m["nutrients"].get(k) is None for m in meals) for k in ALL_NUTRIENTS},
    }


@router.get("/history")
async def history(limit: int = Query(20, ge=1, le=100), before: str | None = Query(None, description="cursor: meal id"),
                  user: dict = Depends(current_user)):
    """Newest-first list of everything logged, cursor-paginated by meal id."""
    q: dict = {"user_id": user["_id"]}
    if before:
        q["_id"] = {"$lt": oid(before)}
    docs = await get_db().meals.find(q).sort("_id", -1).limit(limit + 1).to_list(limit + 1)
    more = len(docs) > limit
    docs = docs[:limit]
    return {"items": [meal_out(m) for m in docs], "next_cursor": str(docs[-1]["_id"]) if more else None}


@router.get("/usual")
async def usual_portion(food_id: str = Query(max_length=60), user: dict = Depends(current_user)):
    """The portion this user logs most often for a food (last 20 times; ties go to the most recent)."""
    docs = await get_db().meals.find({"user_id": user["_id"], "food_id": food_id},
                                     {"serving_label": 1, "quantity": 1, "size": 1}).sort("created_at", -1).limit(20).to_list(20)
    if not docs:
        return {"usual": None}
    counts = Counter((d["serving_label"], d["quantity"], d.get("size", "medium")) for d in docs)  # ties: newest first
    (label, qty, size), n = counts.most_common(1)[0]
    return {"usual": {"serving_label": label, "quantity": qty, "size": size, "times": n}}


@router.patch("/{meal_id}")
async def update_meal(meal_id: str, body: MealPatch, user: dict = Depends(writer)):
    db = get_db()
    m = await db.meals.find_one({"_id": oid(meal_id), "user_id": user["_id"]})
    if not m:
        raise HTTPException(404, "No such meal")
    changes = body.model_dump(exclude_none=True)
    upd: dict = {}
    if "meal_type" in changes:
        upd["meal_type"] = changes["meal_type"]
    if "date" in changes:
        upd["date"] = changes["date"].isoformat()
    if {"food_id", "serving_label", "quantity", "size"} & changes.keys():
        food_id = changes.get("food_id", m["food_id"])
        label = changes.get("serving_label", m["serving_label"] if food_id == m["food_id"] else None)
        if label is None:
            raise HTTPException(422, "Pick a serving size for the new food")
        # an unchanged custom food uses the copy stored in the meal
        same_custom = food_id == m["food_id"] and m.get("custom_food")
        food = m["custom_food"] if same_custom else await resolve_food(food_id, user)
        upd.update(computed_fields(food, label, changes.get("quantity", m["quantity"]),
                                   changes.get("size", m.get("size", "medium"))))
    if not upd:
        return meal_out(m)
    await db.meals.update_one({"_id": m["_id"]}, {"$set": upd})
    if "food_id" in changes and changes["food_id"] != m["food_id"] and m.get("photo_id"):
        photo = await db.photos.find_one({"_id": m["photo_id"], "user_id": user["_id"]}, {"thumb": 0})
        if photo:
            await record_correction(user, photo, changes["food_id"])
    m.update(upd)
    return meal_out(m)


@router.delete("/{meal_id}", status_code=204)
async def delete_meal(meal_id: str, user: dict = Depends(writer)):
    db = get_db()
    m = await db.meals.find_one_and_delete({"_id": oid(meal_id), "user_id": user["_id"]})
    if not m:
        raise HTTPException(404, "No such meal")
    if m.get("photo_id"):
        # keep the correction (it is still a valid labelled example); the photo itself goes
        await db.photos.delete_one({"_id": m["photo_id"], "user_id": user["_id"]})
    return Response(status_code=204)
