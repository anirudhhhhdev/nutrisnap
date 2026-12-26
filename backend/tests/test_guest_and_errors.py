from datetime import datetime, timedelta, timezone

import pymongo
import pytest

from app import ratelimit
from app.config import get_settings
from tests.conftest import FIXTURES, needs_model


def files(name="pizza.jpg"):
    return {"image": ("p.jpg", (FIXTURES / name).read_bytes(), "image/jpeg")}


@needs_model
def test_guest_gets_a_result_and_nothing_is_stored(client):
    s = get_settings()
    with pymongo.MongoClient(s.mongo_uri) as mc:
        before = mc[s.mongo_db].photos.count_documents({})
        r = client.post("/api/recognize/guest", files=files())
        assert r.status_code == 200 and len(r.json()["candidates"]) == 5 and r.json()["photo_id"] is None
        assert mc[s.mongo_db].photos.count_documents({}) == before


@needs_model
def test_guest_is_rate_limited(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "guest_recognize_per_hour", 1)
    ratelimit.reset()
    assert client.post("/api/recognize/guest", files=files()).status_code == 200
    r = client.post("/api/recognize/guest", files=files())
    assert r.status_code == 429 and int(r.headers["retry-after"]) > 0


@needs_model
def test_logged_photo_still_expires_after_24h(client, new_user):
    """Regression: logging a meal used to remove the photo's expiry, so it was kept for ever."""
    pid = client.post("/api/recognize", files=files(), headers=new_user).json()["photo_id"]
    m = client.post("/api/meals", headers=new_user, json={"food_id": "roti", "date": "2026-03-10", "meal_type": "lunch",
                                                          "serving_label": "1 roti", "quantity": 1, "photo_id": pid}).json()
    assert m["photo_id"] == pid
    s = get_settings()
    with pymongo.MongoClient(s.mongo_uri, tz_aware=True) as mc:
        db = mc[s.mongo_db]
        from bson import ObjectId
        left = db.photos.find_one({"_id": ObjectId(pid)})["expires_at"] - datetime.now(timezone.utc)
        assert timedelta(hours=23) < left <= timedelta(hours=24)
        assert db.photos.index_information()["expires_at_1"]["expireAfterSeconds"] == 0
        # once it has expired the diary stops pointing at it
        db.meals.update_one({"_id": ObjectId(m["id"])}, {"$set": {"photo_expires_at": datetime.now(timezone.utc)}})
    day = client.get("/api/meals", params={"date": "2026-03-10"}, headers=new_user).json()
    assert day["groups"][1]["items"][0]["photo_id"] is None


@pytest.mark.parametrize("method,path,kw,status,code", [
    ("GET", "/api/nope", {}, 404, "not_found"),
    ("PUT", "/api/health", {}, 405, "method_not_allowed"),
    ("GET", "/api/meals?date=2026-01-01", {}, 401, "unauthorized"),
    ("POST", "/api/auth/login", {"json": {}}, 422, "validation_error"),
    ("GET", "/api/foods/unobtainium", {}, 404, "not_found"),
])
def test_every_error_has_detail_and_code(client, method, path, kw, status, code):
    r = client.request(method, path, **kw)
    assert r.status_code == status and set(r.json()) == {"detail", "code"} and r.json()["code"] == code
