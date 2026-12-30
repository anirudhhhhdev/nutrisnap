from datetime import UTC, datetime, timedelta

import pymongo
from bson import ObjectId

from app.config import get_settings
from scripts.expire_old_photos import run


def test_only_photos_without_an_expiry_change_and_only_with_apply():
    s = get_settings()
    soon = datetime.now(UTC) + timedelta(hours=1)
    with pymongo.MongoClient(s.mongo_uri, tz_aware=True) as mc:
        db = mc[s.mongo_db + "_expiry"]
        try:
            old, new, meal = ObjectId(), ObjectId(), ObjectId()
            db.photos.insert_many([{"_id": old}, {"_id": new, "expires_at": soon}])
            db.meals.insert_one({"_id": meal, "photo_id": old, "nutrients": {"kcal": 100}})
            assert run(db, apply=False) == 1
            assert "expires_at" not in db.photos.find_one({"_id": old})
            assert run(db, apply=True) == 1
            assert db.photos.find_one({"_id": old})["expires_at"] > datetime.now(UTC) + timedelta(hours=23)
            assert abs(db.photos.find_one({"_id": new})["expires_at"] - soon) < timedelta(seconds=1)
            m = db.meals.find_one({"_id": meal})
            assert m["nutrients"] == {"kcal": 100} and m["photo_expires_at"]
            assert run(db, apply=True) == 0
        finally:
            mc.drop_database(db.name)
