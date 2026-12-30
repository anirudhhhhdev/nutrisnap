PROFILE = {"age": 22, "sex": "female", "height_cm": 162, "weight_kg": 58, "activity": "light", "goal": "lose"}


def test_profile_roundtrip(client, new_user):
    assert client.get("/api/profile", headers=new_user).json()["profile"] is None
    est = client.post("/api/profile/estimate", json=PROFILE, headers=new_user).json()["targets"]
    r = client.put("/api/profile", json=PROFILE, headers=new_user)
    assert r.status_code == 200
    body = client.get("/api/profile", headers=new_user).json()
    assert body["profile"] == {"targets_enabled": True, **PROFILE} and body["targets"] == est
    assert "10 x 58 kg" in body["targets"]["breakdown"]["bmr_formula"]
    assert client.get("/api/auth/me", headers=new_user).json()["has_profile"] is True


def test_profile_validation(client, new_user):
    r = client.put("/api/profile", json={**PROFILE, "age": 7}, headers=new_user)
    assert r.status_code == 422
    assert client.put("/api/profile", json=PROFILE).status_code == 401


def test_under_18_cannot_save_a_weight_loss_goal(client, new_user):
    r = client.put("/api/profile", json={**PROFILE, "age": 15}, headers=new_user)
    assert r.status_code == 422
    assert "under 18" in r.json()["detail"].lower()
    # logging only is fine
    r = client.put("/api/profile", json={"targets_enabled": False}, headers=new_user)
    assert r.status_code == 200 and r.json()["targets"] is None


def test_estimate_reports_eligibility_for_teen(client, new_user):
    r = client.post("/api/profile/estimate", json={**PROFILE, "age": 15, "goal": "maintain"}, headers=new_user).json()
    assert r["targets"] is None
    assert r["eligibility"]["allowed_goals"] == [] and "under_18" in r["eligibility"]["notices"]


def test_low_bmi_cannot_save_lose(client, new_user):
    thin = {**PROFILE, "weight_kg": 40, "height_cm": 170}  # BMI 13.8
    r = client.put("/api/profile", json=thin, headers=new_user)
    assert r.status_code == 422 and "bmi" in r.json()["detail"].lower()
    assert client.put("/api/profile", json={**thin, "goal": "maintain"}, headers=new_user).status_code == 200


def test_prefer_not_to_say_and_missing_fields(client, new_user):
    r = client.put("/api/profile", json={**PROFILE, "sex": "unspecified"}, headers=new_user)
    assert r.status_code == 200 and r.json()["targets"]["kcal"] > 0
    # targets on but fields missing -> 422
    assert client.put("/api/profile", json={"targets_enabled": True, "age": 30}, headers=new_user).status_code == 422
