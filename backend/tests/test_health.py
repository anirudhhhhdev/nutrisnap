"""A11: public health shows only the status; startup survives a database outage; DB errors are 503, not 401."""
import time

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import ServerSelectionTimeoutError

from app import main
from app.config import get_settings


def test_public_health_has_only_status(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "env", "production")
    body = client.get("/api/health").json()
    assert body == {"status": "ok"}


def test_admin_sees_details(client, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "env", "production")
    monkeypatch.setattr(s, "admin_token", "a" * 40)
    assert client.get("/api/health", headers={"X-Admin-Token": "wrong"}).json() == {"status": "ok"}
    body = client.get("/api/health", headers={"X-Admin-Token": "a" * 40}).json()
    assert body["db"] == "connected" and "model_error" in body and "client_ip" in body


def test_development_shows_details(client):
    assert get_settings().env == "development"
    assert client.get("/api/health").json()["db"] == "connected"


def test_db_error_is_503_not_401(client, auth_headers, monkeypatch):
    from app import security

    class DownDB:
        class users:
            @staticmethod
            async def find_one(*_a, **_k):
                raise ServerSelectionTimeoutError("no servers")

    monkeypatch.setattr(security, "get_db", lambda: DownDB)
    r = client.get("/api/auth/me", headers=auth_headers)
    assert r.status_code == 503 and r.json()["code"] == "unavailable"
    # a bad token is still 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_startup_survives_database_outage_and_retries(monkeypatch):
    calls = {"n": 0}

    async def flaky():
        calls["n"] += 1
        if calls["n"] < 3:
            raise ServerSelectionTimeoutError("no servers")

    monkeypatch.setattr(main, "prepare_db_once", flaky)
    monkeypatch.setattr(main, "DB_RETRY_FIRST_S", 0.01)
    with TestClient(main.app) as c:
        assert c.get("/api/health").status_code == 200   # the app booted although the DB was down
        for _ in range(100):
            if main.db_state["ready"]:
                break
            time.sleep(0.01)
        assert main.db_state["ready"] and calls["n"] == 3
