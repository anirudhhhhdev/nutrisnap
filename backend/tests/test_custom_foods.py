def make(client, h, **kw):
    return client.post("/api/custom-foods", json={"name": "Mum's sambar", "serving_label": "1 katori", "kcal": 130, **kw}, headers=h)


def log(client, h, food_id, **kw):
    return client.post("/api/meals", headers=h, json={"food_id": food_id, "date": "2026-03-10", "meal_type": "lunch",
                                                      "serving_label": "1 katori", "quantity": 2, **kw})


def test_missing_values_stay_unknown(client, new_user):
    f = make(client, new_user, protein=5).json()
    assert f["verified"] is False and f["source"] == "Typed in by you" and f["per100g"] is None
    m = log(client, new_user, f["id"]).json()
    assert m["nutrients"] == {"kcal": 260, "protein": 10, "carbs": None, "fat": None, "fibre": None,
                              "sugar": None, "satfat": None}
    assert m["grams"] is None
    day = client.get("/api/meals", params={"date": "2026-03-10"}, headers=new_user).json()
    assert day["totals"]["kcal"] == 260 and day["totals"]["carbs"] == 0
    assert client.get("/api/trends", params={"end": "2026-03-10"}, headers=new_user).status_code == 200
    # no weight given, so logging by gram isn't possible
    assert log(client, new_user, f["id"], serving_label="gram", quantity=50).status_code == 422


def test_by_gram_when_weight_known(client, new_user):
    f = make(client, new_user, grams=200, fat=4).json()
    m = log(client, new_user, f["id"], serving_label="gram", quantity=100).json()
    assert m["nutrients"]["kcal"] == 65 and m["nutrients"]["fat"] == 2 and m["nutrients"]["protein"] is None


def test_private_and_meal_survives_delete(client, new_user, auth_headers):
    f = make(client, new_user).json()
    assert log(client, auth_headers, f["id"]).status_code == 404
    assert client.delete(f"/api/custom-foods/{f['id']}", headers=auth_headers).status_code == 404
    m = log(client, new_user, f["id"]).json()
    assert client.delete(f"/api/custom-foods/{f['id']}", headers=new_user).status_code == 204
    r = client.patch(f"/api/meals/{m['id']}", json={"quantity": 1}, headers=new_user)
    assert r.status_code == 200 and r.json()["nutrients"]["kcal"] == 130
    assert log(client, new_user, f["id"]).status_code == 404
    assert log(client, new_user, "custom-nonsense").status_code == 404


def test_validation(client, new_user):
    assert make(client, new_user, name="  ").status_code == 422
    assert make(client, new_user, serving_label="gram").status_code == 422
    assert make(client, new_user, kcal=-1).status_code == 422


def test_usual_portion(client, new_user):
    def usual():
        return client.get("/api/meals/usual", params={"food_id": "roti"}, headers=new_user).json()["usual"]
    assert usual() is None
    for q in (3, 2, 3):
        client.post("/api/meals", headers=new_user, json={"food_id": "roti", "date": "2026-03-10", "meal_type": "lunch",
                                                          "serving_label": "1 roti", "quantity": q})
    assert usual() == {"serving_label": "1 roti", "quantity": 3, "size": "medium", "times": 2}
