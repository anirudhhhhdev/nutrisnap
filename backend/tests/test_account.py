"""A10: change password, log out everywhere, delete account with all data, export."""
import csv
import io
import uuid

from .conftest import FIXTURES, MODELS_PRESENT


def _account(client, password="goodpass123"):
    email = f"acc{uuid.uuid4().hex[:8]}@example.com"
    r = client.post("/api/auth/register", json={"name": "Acc", "email": email, "password": password})
    assert r.status_code == 201
    return email, {"Authorization": f"Bearer {r.json()['token']}"}


def _log_meal(client, h):
    r = client.post("/api/meals", headers=h, json={"food_id": "roti", "date": "2026-12-01", "meal_type": "lunch",
                                                   "serving_label": "1 roti", "quantity": 2})
    assert r.status_code == 201
    return r.json()


def test_change_password_revokes_old_tokens(client):
    email, h = _account(client)
    r = client.post("/api/auth/change-password", headers=h,
                    json={"current_password": "wrongpass1", "new_password": "newpass1234"})
    assert r.status_code == 400
    r = client.post("/api/auth/change-password", headers=h,
                    json={"current_password": "goodpass123", "new_password": "short"})
    assert r.status_code == 422
    r = client.post("/api/auth/change-password", headers=h,
                    json={"current_password": "goodpass123", "new_password": "newpass1234"})
    assert r.status_code == 200
    new_h = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/api/auth/me", headers=h).status_code == 401       # old session revoked
    assert client.get("/api/auth/me", headers=new_h).status_code == 200   # this device stays signed in
    assert client.post("/api/auth/login", json={"email": email, "password": "goodpass123"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": "newpass1234"}).status_code == 200


def test_logout_everywhere(client):
    email, h1 = _account(client)
    h2 = {"Authorization": f"Bearer {client.post('/api/auth/login', json={'email': email, 'password': 'goodpass123'}).json()['token']}"}
    assert client.post("/api/auth/logout-all", headers=h1).status_code == 204
    assert client.get("/api/auth/me", headers=h1).status_code == 401
    assert client.get("/api/auth/me", headers=h2).status_code == 401
    assert client.post("/api/auth/login", json={"email": email, "password": "goodpass123"}).status_code == 200


def test_delete_account_removes_everything(client):
    from pymongo import MongoClient

    from app.config import get_settings
    email, h = _account(client)
    client.put("/api/profile", headers=h, json={"age": 30, "sex": "female", "height_cm": 160, "weight_kg": 60,
                                                "activity": "light", "goal": "maintain"})
    _log_meal(client, h)
    if MODELS_PRESENT:
        r = client.post("/api/recognize", headers=h, files={"image": ("p.jpg", (FIXTURES / "pizza.jpg").read_bytes(), "image/jpeg")})
        pid = r.json()["photo_id"]
        # log it as something else, so a correction (personalisation embedding) is stored too
        client.post("/api/meals", headers=h, json={"food_id": "roti", "date": "2026-12-01", "meal_type": "lunch",
                                                   "serving_label": "1 roti", "quantity": 1, "photo_id": pid})
    with MongoClient(get_settings().mongo_uri) as mc:
        db = mc[get_settings().mongo_db]
        uid = db.users.find_one({"email": email})["_id"]
        assert db.meals.count_documents({"user_id": uid}) >= 1
        if MODELS_PRESENT:
            assert db.photos.count_documents({"user_id": uid}) == 1
            assert db.corrections.count_documents({"user_id": uid}) == 1

        assert client.request("DELETE", "/api/auth/me", headers=h, json={"password": "wrong-pass", "confirm": "DELETE"}).status_code == 400
        assert client.request("DELETE", "/api/auth/me", headers=h, json={"password": "goodpass123", "confirm": "delete"}).status_code == 422
        assert client.request("DELETE", "/api/auth/me", headers=h, json={"password": "goodpass123", "confirm": "DELETE"}).status_code == 204

        assert db.users.count_documents({"_id": uid}) == 0
        for coll in ("meals", "photos", "corrections"):
            assert db[coll].count_documents({"user_id": uid}) == 0, coll
    assert client.get("/api/auth/me", headers=h).status_code == 401
    # the email can be used again
    assert client.post("/api/auth/register", json={"name": "Again", "email": email, "password": "goodpass123"}).status_code == 201


def test_export_json_and_csv(client):
    email, h = _account(client)
    _log_meal(client, h)
    j = client.get("/api/auth/export?format=json", headers=h)
    assert j.status_code == 200 and "attachment" in j.headers["content-disposition"]
    body = j.json()
    assert body["account"]["email"] == email and len(body["meals"]) == 1
    assert body["meals"][0]["food_name"] == "Roti / Chapati" or body["meals"][0]["food_id"] == "roti"
    assert "password_hash" not in str(body)
    c = client.get("/api/auth/export?format=csv", headers=h)
    assert c.status_code == 200 and c.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(c.text)))
    assert len(rows) == 1 and rows[0]["kcal"] and rows[0]["date"] == "2026-12-01"
