"""The shared demo account (A1, A2).

- The meals are GENERATED: drawn at random from the fixed menus below. They are not a real person's log,
  and the UI says so. Dates are relative to "now", so the demo always covers the last 30 days
  including today's breakfast and lunch.
- When someone opens the demo and its data is older than 12 hours, it is replaced in the background.
- The login is public, so demo writes are capped, nothing the demo user does trains the
  personalisation, uploaded photos are not kept, and the password can't be changed.
"""
from __future__ import annotations

import logging
import random
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from fastapi import Depends, HTTPException, Request

from . import ratelimit
from .db import get_db
from .foods import by_id
from .security import current_user, hash_password
from .services.nutrition import grams_for, nutrients_for

log = logging.getLogger(__name__)

EMAIL = "demo@nutrisnap.app"
PASSWORD = "demo1234"  # public on purpose
NAME = "Rohan Mehta"
PROFILE = {"targets_enabled": True, "age": 24, "sex": "male", "height_cm": 174, "weight_kg": 72,
           "activity": "light", "goal": "lose"}
STALE_AFTER = timedelta(hours=12)
IST = timezone(timedelta(hours=5, minutes=30))

# each option: list of (food_id, serving_label, quantity)
BREAKFAST = [
    [("poha", "1 plate", 1), ("masala-chai", "1 cup", 1)],
    [("idli", "1 idli", 3), ("sambar", "1 katori", 1), ("coconut-chutney", "1 tbsp", 2)],
    [("aloo-paratha", "1 paratha", 2), ("curd", "1 katori", 1)],
    [("upma", "1 bowl", 1), ("filter-coffee", "1 tumbler", 1)],
    [("oatmeal", "1 bowl", 1), ("banana", "1 medium", 1)],
    [("masala-dosa", "1 dosa", 1), ("sambar", "1 katori", 1)],
    [("omelette", "1 omelette (2 eggs)", 1), ("brown-bread", "1 slice", 2), ("masala-chai", "1 cup", 1)],
]
LUNCH = [
    [("roti", "1 roti", 3), ("dal-tadka", "1 katori", 1), ("bhindi-masala", "1 katori", 1), ("plain-rice", "1 katori", 1)],
    [("rajma", "1 katori", 1), ("plain-rice", "1 plate", 1), ("raita", "1 katori", 1)],
    [("chole", "1 katori", 1), ("roti", "1 roti", 3), ("green-salad", "1 bowl", 1)],
    [("curd-rice", "1 bowl", 1), ("sambar", "1 katori", 1)],
    [("chicken-biryani", "1 plate", 1), ("raita", "1 katori", 1)],
    [("roti", "1 roti", 2), ("palak-paneer", "1 katori", 1), ("dal-tadka", "1 katori", 1)],
    [("veg-burger", "1 burger", 1), ("french-fries", "medium", 1)],
]
SNACKS = [
    [("masala-chai", "1 cup", 1), ("samosa", "1 samosa", 1)],
    [("apple", "1 medium", 1)],
    [("sprouts-salad", "1 bowl", 1)],
    [("masala-chai", "1 cup", 1), ("dhokla", "1 piece", 3)],
    [("almonds", "1 handful", 1)],
    [("vada-pav", "1 vada pav", 1)],
    [("chaas", "1 glass", 1)],
    [("pani-puri", "1 plate (6)", 1)],
]
DINNER = [
    [("roti", "1 roti", 3), ("paneer-butter-masala", "1 katori", 1), ("dal-makhani", "1 katori", 1)],
    [("khichdi", "1 bowl", 1), ("curd", "1 katori", 1)],
    [("roti", "1 roti", 3), ("chicken-curry", "1 katori", 1), ("green-salad", "1 bowl", 1)],
    [("pizza", "1 slice", 3)],
    [("roti", "1 roti", 2), ("mixed-veg", "1 katori", 1), ("dal-tadka", "1 katori", 1)],
    [("hakka-noodles", "1 plate", 1), ("manchurian", "1 bowl", 1)],
    [("pav-bhaji", "1 plate", 1)],
    [("fish-curry", "1 katori", 1), ("plain-rice", "1 plate", 1)],
]
MEALS = [("breakfast", BREAKFAST, 8), ("lunch", LUNCH, 13), ("snacks", SNACKS, 17), ("dinner", DINNER, 20)]




def is_demo(user: dict) -> bool:
    return user.get("email") == EMAIL


def demo_meals(uid: ObjectId, now: datetime, seed: int = 42) -> list[dict]:
    """30 days of meals ending today (Indian time), today with breakfast and lunch only."""
    rng = random.Random(seed)
    today = now.astimezone(IST).date()
    foods, docs = by_id(), []
    for back in range(30, -1, -1):
        day = today - timedelta(days=back)
        if back > 10 and rng.random() < 0.12:
            continue  # a few missed days, but a live streak for the last ~10
        for meal_type, options, hour in MEALS:
            if back == 0 and meal_type not in ("breakfast", "lunch"):
                continue
            if meal_type == "snacks" and rng.random() < 0.3:
                continue
            for food_id, label, qty in rng.choice(options):
                if food_id == "roti":
                    qty = rng.choice([2, 3, 3, 4])
                food = foods[food_id]
                grams = grams_for(food, label, qty)
                ts = datetime(day.year, day.month, day.day, hour, rng.randint(0, 50), tzinfo=IST).astimezone(timezone.utc)
                docs.append({"user_id": uid, "date": day.isoformat(), "meal_type": meal_type, "food_id": food_id,
                             "food_name": food["name"], "serving_label": label, "quantity": qty, "grams": grams,
                             "nutrients": nutrients_for(food, grams), "source": "search", "created_at": min(ts, now)})
    return docs


async def reseed(uid: ObjectId, now: datetime | None = None) -> int:
    """Replace everything the demo user has. New meals go in before the old ones come out, so
    nobody sees an empty diary in between."""
    db = get_db()
    now = now or datetime.now(timezone.utc)
    old = [m["_id"] async for m in db.meals.find({"user_id": uid}, {"_id": 1})]
    docs = demo_meals(uid, now)
    await db.meals.insert_many(docs)
    await db.meals.delete_many({"_id": {"$in": old}})
    for coll in ("photos", "corrections", "custom_foods"):
        await db[coll].delete_many({"user_id": uid})
    await db.users.update_one({"_id": uid}, {"$set": {"profile": PROFILE, "name": NAME, "demo_seeded_at": now}})
    return len(docs)


async def ensure_demo_user() -> ObjectId:
    db = get_db()
    user = await db.users.find_one({"email": EMAIL}, {"_id": 1})
    if user:
        return user["_id"]
    return (await db.users.insert_one({"name": NAME, "email": EMAIL, "password_hash": hash_password(PASSWORD),
                                       "profile": PROFILE, "created_at": datetime.now(timezone.utc)})).inserted_id


async def refresh_if_stale(user: dict) -> bool:
    """Run as a background task when the demo user signs in or opens the app."""
    if not is_demo(user):
        return False
    now = datetime.now(timezone.utc)
    before = user.get("demo_seeded_at")
    # claim the job atomically: of several visitors arriving together, only one re-seeds
    claimed = await get_db().users.update_one(
        {"_id": user["_id"], "$or": [{"demo_seeded_at": {"$exists": False}}, {"demo_seeded_at": None},
                                     {"demo_seeded_at": {"$lt": now - STALE_AFTER}}]},
        {"$set": {"demo_seeded_at": now}})
    if not claimed.modified_count:
        return False
    try:
        n = await reseed(user["_id"], now)
        log.info("demo account re-seeded with %d meals", n)
        return True
    except Exception:
        await get_db().users.update_one({"_id": user["_id"]}, {"$set": {"demo_seeded_at": before}})
        log.exception("demo re-seed failed; the next visit tries again")
        return False


async def writer(request: Request, user: dict = Depends(current_user)) -> dict:
    """current_user, for endpoints that write: also applies the demo account's hourly caps."""
    if is_demo(user):
        lim = ratelimit.limiters()
        msg = "The demo account has a limit on changes per hour. Sign up free to keep going."
        retry = lim.demo_writes_ip.retry_after(ratelimit.client_ip(request)) or lim.demo_writes.retry_after("demo")
        if retry is not None:
            raise ratelimit.too_many(retry, msg)
        lim.demo_writes_ip.hit(ratelimit.client_ip(request))
        lim.demo_writes.hit("demo")
    return user


async def not_demo(user: dict = Depends(current_user)) -> dict:
    """For account settings: the demo login is shared, so nobody may change or delete it."""
    if is_demo(user):
        raise HTTPException(403, "The shared demo account can't be changed. Sign up free to try this.")
    return user
