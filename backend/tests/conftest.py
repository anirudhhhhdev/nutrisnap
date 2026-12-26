import os
import uuid
from pathlib import Path

os.environ["MONGO_DB"] = f"test_nutrisnap_{uuid.uuid4().hex[:8]}"
# every test client shares one address; individual tests lower these limits to test them
for _k in ("REGISTER_PER_HOUR", "RECOGNIZE_PER_HOUR_USER", "RECOGNIZE_PER_HOUR_IP", "DEMO_WRITES_PER_HOUR",
           "DEMO_WRITES_PER_HOUR_TOTAL", "GUEST_RECOGNIZE_PER_HOUR", "GUEST_RECOGNIZE_PER_HOUR_TOTAL"):
    os.environ[_k] = "100000"

import pytest
from fastapi.testclient import TestClient

from app import ratelimit
from app.config import get_settings
from app.main import app

FIXTURES = Path(__file__).parent / "fixtures"
MODELS_PRESENT = any((get_settings().model_dir / f).exists()
                     for f in ("vision_model_int8.onnx", "vision_model_quantized.onnx"))
needs_model = pytest.mark.skipif(not MODELS_PRESENT, reason="run `python -m scripts.download_models` first")


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c
    import pymongo
    with pymongo.MongoClient(get_settings().mongo_uri) as mc:
        mc.drop_database(os.environ["MONGO_DB"])


def _register(client) -> dict:
    r = client.post("/api/auth/register", json={"name": "Test", "email": f"t{uuid.uuid4().hex[:8]}@example.com",
                                                "password": "secret123"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture(scope="session")
def auth_headers(client):
    return _register(client)


@pytest.fixture
def new_user(client):
    """A fresh user per test, for tests that need an empty diary."""
    return _register(client)


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    """Rate-limit state never leaks between tests."""
    ratelimit.reset()
    yield
    ratelimit.reset()
