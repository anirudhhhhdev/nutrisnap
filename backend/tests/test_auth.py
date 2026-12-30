def test_health(client):
    body = client.get("/api/health").json()
    assert body["db"] == "connected"


def test_register_login_me(client):
    body = {"name": "Asha", "email": "asha@example.com", "password": "secret123"}
    assert client.post("/api/auth/register", json=body).status_code == 201
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 409 and r.json()["code"] == "conflict"
    assert client.post("/api/auth/login", json={"email": body["email"], "password": "wrong"}).status_code == 401
    tok = client.post("/api/auth/login", json={"email": body["email"], "password": "secret123"}).json()["token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()
    assert me["email"] == "asha@example.com" and me["has_profile"] is False
    assert client.get("/api/auth/me").status_code == 401


def test_validation_error_shape(client):
    r = client.post("/api/auth/register", json={"name": "", "email": "nope", "password": "1"})
    assert r.status_code == 422
    assert r.json()["code"] == "validation_error" and isinstance(r.json()["detail"], list)


# --- A9: password length rules -----------------------------------------------------------------
import uuid as _uuid  # noqa: E402

LONG_ASCII = "a" * 73                      # 73 bytes
LONG_EMOJI = "🍛" * 19                     # 19 chars but 76 bytes in UTF-8
OK_72 = "b" * 72


def _email():
    return f"pw{_uuid.uuid4().hex[:8]}@example.com"


def test_password_too_long_is_a_clear_422_not_a_500(client):
    for pw in (LONG_ASCII, LONG_EMOJI):
        r = client.post("/api/auth/register", json={"name": "L", "email": _email(), "password": pw})
        assert r.status_code == 422, r.text
        assert "72 bytes" in str(r.json()["detail"])


def test_password_of_exactly_72_bytes_works(client):
    email = _email()
    assert client.post("/api/auth/register", json={"name": "L", "email": email, "password": OK_72}).status_code == 201
    assert client.post("/api/auth/login", json={"email": email, "password": OK_72}).status_code == 200


def test_password_minimum_is_8(client):
    r = client.post("/api/auth/register", json={"name": "S", "email": _email(), "password": "1234567"})
    assert r.status_code == 422 and "8" in str(r.json()["detail"])


def test_login_with_overlong_password_is_401_not_500(client):
    email = _email()
    client.post("/api/auth/register", json={"name": "L", "email": email, "password": "goodpass123"})
    for pw in (LONG_ASCII, LONG_EMOJI):
        r = client.post("/api/auth/login", json={"email": email, "password": pw})
        assert r.status_code == 401, r.text


def test_verify_password_returns_false_on_value_error():
    from app.security import hash_password, verify_password
    h = hash_password("goodpass123")
    assert verify_password(LONG_EMOJI, h) is False
