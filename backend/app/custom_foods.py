"""Foods a user typed in themselves (B4). Private to that user.

Only calories are required. Anything the user leaves out is stored as null ("not known") and never
filled in with a guess; daily totals simply skip it.
"""
from datetime import UTC, datetime

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field, field_validator

from .db import get_db
from .demo import writer
from .foods import get_food
from .security import current_user
from .services.nutrition import ALL_NUTRIENTS

router = APIRouter(prefix="/api/custom-foods", tags=["custom foods"])
PREFIX = "custom-"
MAX_PER_USER = 200


class CustomFoodIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    serving_label: str = Field(default="1 serving", min_length=1, max_length=40)
    kcal: float = Field(ge=0, le=5000)  # everything here is per serving
    protein: float | None = Field(default=None, ge=0, le=500)
    carbs: float | None = Field(default=None, ge=0, le=1000)
    fat: float | None = Field(default=None, ge=0, le=500)
    fibre: float | None = Field(default=None, ge=0, le=200)
    sugar: float | None = Field(default=None, ge=0, le=1000)
    satfat: float | None = Field(default=None, ge=0, le=500)
    grams: float | None = Field(default=None, gt=0, le=3000)

    @field_validator("name", "serving_label")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Please fill this in")
        return v.strip()

    @field_validator("serving_label")
    @classmethod
    def not_reserved(cls, v: str) -> str:
        if v.lower() in ("gram", "grams"):
            raise ValueError("Name the serving, for example '1 bowl'")
        return v


def public_custom(d: dict) -> dict:
    """Same shape as a catalogue food, so the UI and the meal code can treat both alike."""
    servings = [{"label": d["serving_label"], "grams": d.get("grams")}]
    per100g = None
    if d.get("grams"):
        servings.append({"label": "gram", "grams": 1.0})
        per100g = {k: None if d.get(k) is None else round(d[k] * 100 / d["grams"], 2) for k in ALL_NUTRIENTS}
    return {"id": f"{PREFIX}{d['_id']}", "name": d["name"], "cuisine": "custom", "category": "your food",
            "per100g": per100g, "per_serving": {k: d.get(k) for k in ALL_NUTRIENTS}, "servings": servings, "aliases": [],
            "source": "Typed in by you", "verified": False, "custom": True, "servings_source": "you"}


async def resolve_food(food_id: str, user: dict) -> dict:
    """A catalogue food, or one of this user's own foods."""
    if not food_id.startswith(PREFIX):
        return get_food(food_id)
    raw = food_id[len(PREFIX):]
    d = await get_db().custom_foods.find_one({"_id": ObjectId(raw), "user_id": user["_id"]}) if ObjectId.is_valid(raw) else None
    if not d:
        raise HTTPException(404, "That food isn't in your list any more")
    return public_custom(d)


@router.get("")
async def list_custom(user: dict = Depends(current_user)):
    docs = await get_db().custom_foods.find({"user_id": user["_id"]}).sort("name", 1).to_list(MAX_PER_USER)
    return {"items": [public_custom(d) for d in docs]}


@router.post("", status_code=201)
async def create_custom(body: CustomFoodIn, user: dict = Depends(writer)):
    db = get_db()
    if await db.custom_foods.count_documents({"user_id": user["_id"]}) >= MAX_PER_USER:
        raise HTTPException(409, f"You can save up to {MAX_PER_USER} foods. Delete one you no longer use.")
    doc = {"user_id": user["_id"], **body.model_dump(), "created_at": datetime.now(UTC)}
    doc["_id"] = (await db.custom_foods.insert_one(doc)).inserted_id
    return public_custom(doc)


@router.delete("/{food_id}", status_code=204)
async def delete_custom(food_id: str, user: dict = Depends(writer)):
    """Meals already logged with it keep their numbers."""
    await resolve_food(food_id, user)
    await get_db().custom_foods.delete_one({"_id": ObjectId(food_id[len(PREFIX):]), "user_id": user["_id"]})
    return Response(status_code=204)
