"""A5-A8: client IP from proxies, lockout policy, bounded limiter memory, sign-up and recognition limits."""
import uuid

import pytest
from starlette.requests import Request

from app import ratelimit
from app.config import get_settings
from app.ratelimit import Backoff, SlidingWindow, client_ip


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


# ---------- A7: bounded, expiring limiter memory ----------
def test_sliding_window_blocks_and_expires():
    clock = Clock()
    w = SlidingWindow(limit=3, window_s=60, clock=clock)
    for _ in range(3):
        assert w.retry_after("k") is None
        w.hit("k")
    assert w.retry_after("k") == 60
    clock.t += 61
    assert w.retry_after("k") is None


def test_limiter_memory_is_bounded_by_size():
    w = SlidingWindow(limit=5, window_s=300, maxsize=100, clock=Clock())
    for i in range(10_000):
        w.hit(f"203.0.113.{i}")
    assert len(w) <= 100


def test_limiter_forgets_old_keys():
    clock = Clock()
    w = SlidingWindow(limit=5, window_s=300, clock=clock)
    for i in range(500):
        w.hit(("ip", f"user{i}@example.com"))
    clock.t += 301
    w.expire()
    assert len(w) == 0


def test_backoff_grows_and_caps():
    clock = Clock()
    b = Backoff(free_failures=3, base_s=1, max_s=30, window_s=900, clock=clock)
    delays = []
    for _ in range(12):
        delays.append(b.retry_after("e"))
        b.fail("e")
    assert delays[:4] == [None, None, None, 1]   # 3 free failures, then 1 s
    assert max(d or 0 for d in delays) <= 30
    assert b.retry_after("e") == 30
    clock.t += 31
    assert b.retry_after("e") is None            # waited long enough: one more try is allowed
    b.reset("e")
    assert b.retry_after("e") is None


# ---------- A5: client IP ----------
def _req(xff=None, secret=None, host="198.51.100.9"):
    headers = []
    if xff is not None:
        headers.append((b"x-forwarded-for", xff.encode()))
    if secret is not None:
        headers.append((b"x-proxy-secret", secret.encode()))
    return Request({"type": "http", "headers": headers, "client": (host, 1234)})


@pytest.fixture
def proxied(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "trust_proxy", True)
    monkeypatch.setattr(s, "proxy_hops", 1)
    monkeypatch.setattr(s, "proxy_secret", "s" * 40)
    return s


def test_development_ignores_forwarded_headers():
    assert get_settings().trust_proxy is False
    assert client_ip(_req("10.0.0.1, 10.0.0.2")) == "198.51.100.9"


def test_rightmost_entry_added_by_render_wins(proxied):
    # the client wrote "10.0.0.1"; Render appended the address that really connected
    assert client_ip(_req("10.0.0.1, 203.0.113.7")) == "203.0.113.7"
    assert client_ip(_req("203.0.113.7")) == "203.0.113.7"


def test_vercel_hop_trusted_only_with_the_secret(proxied):
    # Vercel overwrites X-Forwarded-For with the real client; Render then appends Vercel's address
    assert client_ip(_req("192.0.2.44, 76.76.21.9", secret="s" * 40)) == "192.0.2.44"
    assert client_ip(_req("192.0.2.44, 76.76.21.9", secret="wrong")) == "76.76.21.9"
    assert client_ip(_req("192.0.2.44, 76.76.21.9")) == "76.76.21.9"


def test_missing_or_garbage_header_falls_back_to_socket(proxied):
    assert client_ip(_req()) == "198.51.100.9"
    assert client_ip(_req("not-an-ip")) == "198.51.100.9"


# ---------- API level ----------
def _new_account(client, password="goodpass123"):
    email = f"rl{uuid.uuid4().hex[:8]}@example.com"
    assert client.post("/api/auth/register", json={"name": "R", "email": email, "password": password}).status_code == 201
    return email


def test_spoofed_forwarded_for_cannot_reset_the_counter(client, proxied):
    email = _new_account(client)
    for n in range(5):
        h = {"X-Forwarded-For": f"10.0.0.{n}, 203.0.113.7"}
        assert client.post("/api/auth/login", json={"email": email, "password": "wrong"}, headers=h).status_code == 401
    h = {"X-Forwarded-For": "10.0.0.99, 203.0.113.7"}
    r = client.post("/api/auth/login", json={"email": email, "password": "goodpass123"}, headers=h)
    assert r.status_code == 429 and "Retry-After" in r.headers


def test_attacker_cannot_lock_out_the_owner(client, proxied):
    email = _new_account(client)
    attacker = {"X-Forwarded-For": "203.0.113.66"}
    for _ in range(5):
        client.post("/api/auth/login", json={"email": email, "password": "wrong"}, headers=attacker)
    assert client.post("/api/auth/login", json={"email": email, "password": "goodpass123"}, headers=attacker).status_code == 429
    # the owner, from another address, only faces the per-email delay (a few seconds at most), not a 5-minute lock
    owner = {"X-Forwarded-For": "198.51.100.20"}
    r = client.post("/api/auth/login", json={"email": email, "password": "goodpass123"}, headers=owner)
    if r.status_code == 429:
        assert int(r.headers["Retry-After"]) <= get_settings().login_backoff_max_s
        bo = ratelimit.limiters().email_backoff
        later = bo.clock() + int(r.headers["Retry-After"]) + 1
        bo.clock = lambda: later
        r = client.post("/api/auth/login", json={"email": email, "password": "goodpass123"}, headers=owner)
    assert r.status_code == 200


def test_register_is_limited_per_ip(client, proxied, monkeypatch):
    monkeypatch.setattr(get_settings(), "register_per_hour", 2)
    ratelimit.reset()
    h = {"X-Forwarded-For": "203.0.113.50"}
    for _ in range(2):
        r = client.post("/api/auth/register", headers=h,
                        json={"name": "R", "email": f"r{uuid.uuid4().hex[:8]}@example.com", "password": "goodpass123"})
        assert r.status_code == 201
    r = client.post("/api/auth/register", headers=h,
                    json={"name": "R", "email": f"r{uuid.uuid4().hex[:8]}@example.com", "password": "goodpass123"})
    assert r.status_code == 429 and int(r.headers["Retry-After"]) > 0
    # a different address can still sign up
    r = client.post("/api/auth/register", headers={"X-Forwarded-For": "203.0.113.51"},
                    json={"name": "R", "email": f"r{uuid.uuid4().hex[:8]}@example.com", "password": "goodpass123"})
    assert r.status_code == 201


def test_human_wait():
    from app.ratelimit import human_wait
    assert human_wait(5) == "5 s" and human_wait(60) == "1 minute" and human_wait(1234) == "21 minutes"


def test_production_reads_the_visitors_address_without_extra_setting(monkeypatch):
    """Render always puts a proxy in front. Forgetting TRUST_PROXY there would make every visitor share one limit."""
    from app.config import Settings

    monkeypatch.delenv("TRUST_PROXY", raising=False)
    secret = "x" * 40
    assert Settings(_env_file=None, env="production", jwt_secret=secret).trust_proxy is True
    assert Settings(_env_file=None, env="development", jwt_secret=secret).trust_proxy is False
    assert Settings(_env_file=None, env="production", jwt_secret=secret, trust_proxy=False).trust_proxy is False
