from datetime import datetime, timedelta, timezone

import pymongo
import pytest

from app import demo
from app.config import get_settings
from app.ratelimit import reset
from tests.conftest import FIXTURES, needs_model


@pytest.fixture
def mongo(client):
    s = get_settings()
    with pymongo.MongoClient(s.mongo_uri, tz_aware=True) as mc:
        yield mc[s.mongo_db]


@pytest.fixture
def demo_user(client, mongo):
    """A demo account whose data is as if seeded 3 days ago."""
    old = datetime.now(timezone.utc) - timedelta(days=3)
    client.portal.call(demo.ensure_demo_user)
    uid = mongo.users.find_one({"email": demo.EMAIL})["_id"]
    client.portal.call(demo.reseed, uid, old)
    yield uid
    for c in ("meals", "photos", "corrections", "custom_foods"):
        mongo[c].delete_many({"user_id": uid})
    mongo.users.delete_one({"_id": uid})


def login(client) -> dict:
    r = client.post("/api/auth/login", json={"email": demo.EMAIL, "password": demo.PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def newest(mongo, uid) -> str:
    return mongo.meals.find_one({"user_id": uid}, sort=[("date", -1)])["date"]


def test_generated_meals_cover_the_last_30_days():
    now = datetime(2026, 5, 10, 12, 0, tzinfo=timezone.utc)
    docs = demo.demo_meals(None, now)
    dates = {d["date"] for d in docs}
    assert max(dates) == "2026-05-10" and min(dates) >= "2026-04-10" and len(dates) > 20
    assert {d["meal_type"] for d in docs if d["date"] == "2026-05-10"} == {"breakfast", "lunch"}
    assert all(d["created_at"] <= now for d in docs)
    # late evening UTC is already tomorrow in India
    assert max(d["date"] for d in demo.demo_meals(None, now.replace(hour=20))) == "2026-05-11"


def test_meals_are_mostly_indian():
    docs = demo.demo_meals(None, datetime.now(timezone.utc))
    indian = sum(demo.by_id()[d["food_id"]]["cuisine"] == "indian" for d in docs)
    assert indian / len(docs) > 0.7


def test_stale_demo_is_reseeded_on_login(client, mongo, demo_user):
    today = datetime.now(timezone.utc).astimezone(demo.IST).date().isoformat()
    assert newest(mongo, demo_user) < today
    login(client)  # background tasks finish before TestClient returns
    assert newest(mongo, demo_user) == today
    seeded = mongo.users.find_one({"_id": demo_user})["demo_seeded_at"]
    login(client)  # fresh now: not seeded again
    assert mongo.users.find_one({"_id": demo_user})["demo_seeded_at"] == seeded


def test_saved_session_also_triggers_reseed(client, mongo, demo_user):
    h = login(client)
    client.portal.call(demo.reseed, demo_user, datetime.now(timezone.utc) - timedelta(days=3))
    client.get("/api/auth/me", headers=h)
    assert newest(mongo, demo_user) == datetime.now(timezone.utc).astimezone(demo.IST).date().isoformat()


def test_demo_writes_are_capped(client, demo_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo_writes_per_hour", 2)
    reset()
    h = login(client)
    body = {"food_id": "roti", "date": "2026-03-10", "meal_type": "lunch", "serving_label": "1 roti", "quantity": 1}
    assert [client.post("/api/meals", json=body, headers=h).status_code for _ in range(3)] == [201, 201, 429]
    assert client.get("/api/meals", params={"date": "2026-03-10"}, headers=h).status_code == 200  # reading is free


def test_normal_users_are_not_capped(client, new_user, monkeypatch):
    monkeypatch.setattr(get_settings(), "demo_writes_per_hour", 1)
    reset()
    body = {"food_id": "roti", "date": "2026-03-10", "meal_type": "lunch", "serving_label": "1 roti", "quantity": 1}
    assert [client.post("/api/meals", json=body, headers=new_user).status_code for _ in range(3)] == [201] * 3


def test_demo_account_settings_are_locked(client, demo_user):
    h = login(client)
    assert client.post("/api/auth/change-password", headers=h,
                       json={"current_password": demo.PASSWORD, "new_password": "hijacked123"}).status_code == 403
    assert client.post("/api/auth/logout-all", headers=h).status_code == 403
    assert client.request("DELETE", "/api/auth/me", headers=h,
                          json={"password": demo.PASSWORD, "confirm": "DELETE"}).status_code == 403
    assert client.get("/api/auth/me", headers=h).status_code == 200


@needs_model
def test_demo_photos_and_corrections_are_not_kept(client, mongo, demo_user):
    h = login(client)
    r = client.post("/api/recognize", files={"image": ("p.jpg", (FIXTURES / "pizza.jpg").read_bytes(), "image/jpeg")}, headers=h)
    pid = r.json()["photo_id"]
    m = client.post("/api/meals", headers=h, json={"food_id": "roti", "date": "2026-03-10", "meal_type": "lunch",
                                                   "serving_label": "1 roti", "quantity": 1, "photo_id": pid})
    assert m.status_code == 201
    assert client.get(f"/api/photos/{pid}", headers=h).status_code == 404
    doc = mongo.photos.find_one({"user_id": demo_user})
    assert "thumb" not in doc and "embedding" not in doc
    assert mongo.corrections.count_documents({"user_id": demo_user}) == 0
