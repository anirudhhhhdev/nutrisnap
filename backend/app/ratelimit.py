"""Rate limiting and client-IP detection (A5-A8).

Memory is bounded twice: every limiter is a `cachetools.TTLCache`, so a key disappears `window`
seconds after its last event, and the cache never holds more than `maxsize` keys (the least recently
used are dropped first). State lives in this process only; that is fine for one uvicorn worker on
Render's free plan, but several workers or instances would need a shared store (Redis or a Mongo
collection with a TTL index).
"""
from __future__ import annotations

import hmac
import ipaddress
import math
import threading
import time
from collections import deque
from collections.abc import Callable, Hashable
from dataclasses import dataclass

from cachetools import TTLCache
from fastapi import HTTPException, Request

from .config import get_settings

Clock = Callable[[], float]


class SlidingWindow:
    """At most `limit` events per `window_s` seconds per key."""

    def __init__(self, limit: int, window_s: float, maxsize: int = 10_000, clock: Clock = time.monotonic):
        self.limit, self.window_s, self.clock = limit, window_s, clock
        self._lock = threading.Lock()
        self._cache: TTLCache = TTLCache(maxsize=maxsize, ttl=window_s, timer=lambda: self.clock())

    def __len__(self) -> int:
        return len(self._cache)

    def expire(self) -> None:
        with self._lock:
            self._cache.expire()

    def _events(self, key: Hashable) -> deque:
        q = self._cache.get(key) or deque()
        cutoff = self.clock() - self.window_s
        while q and q[0] <= cutoff:
            q.popleft()
        return q

    def retry_after(self, key: Hashable) -> int | None:
        """Seconds until another event is allowed, or None if it is allowed now."""
        with self._lock:
            q = self._events(key)
            if len(q) < self.limit:
                return None
            return max(1, math.ceil(q[0] + self.window_s - self.clock()))

    def hit(self, key: Hashable) -> None:
        with self._lock:
            q = self._events(key)
            q.append(self.clock())
            self._cache[key] = q  # re-inserting refreshes the key's expiry

    def reset(self, key: Hashable) -> None:
        with self._lock:
            self._cache.pop(key, None)


class Backoff:
    """A growing delay per key instead of a hard lock: after `free_failures` failures, each new
    attempt has to wait base_s, 2*base_s, 4*base_s ... (capped at max_s) after the previous failure."""

    def __init__(self, free_failures: int, base_s: float, max_s: float, window_s: float,
                 maxsize: int = 10_000, clock: Clock = time.monotonic):
        self.free, self.base_s, self.max_s, self.clock = free_failures, base_s, max_s, clock
        self._lock = threading.Lock()
        self._cache: TTLCache = TTLCache(maxsize=maxsize, ttl=window_s, timer=lambda: self.clock())

    def delay_for(self, failures: int) -> float:
        if failures < self.free:
            return 0.0
        return min(self.max_s, self.base_s * 2 ** (failures - self.free))

    def retry_after(self, key: Hashable) -> int | None:
        with self._lock:
            state = self._cache.get(key)
        if not state:
            return None
        failures, last = state
        wait = last + self.delay_for(failures) - self.clock()
        return math.ceil(wait) if wait > 0 else None

    def fail(self, key: Hashable) -> None:
        with self._lock:
            failures, _ = self._cache.get(key) or (0, 0.0)
            self._cache[key] = (failures + 1, self.clock())

    def reset(self, key: Hashable) -> None:
        with self._lock:
            self._cache.pop(key, None)


@dataclass
class Limiters:
    login_ip_email: SlidingWindow   # A6: hard limit per (IP, email)
    login_ip: SlidingWindow         # failures from one IP across all emails (credential stuffing)
    email_backoff: Backoff          # A6: per email, from any IP: growing delay, never a long lock
    register_ip: SlidingWindow      # A8
    recognize_user: SlidingWindow   # A8
    recognize_ip: SlidingWindow     # A8 (also covers guest recognition)
    demo_writes_ip: SlidingWindow   # A2: writes by one visitor using the shared demo account
    demo_writes: SlidingWindow      # A2: ... and by all of them together
    guest_ip: SlidingWindow         # A4: recognition without an account
    guest_total: SlidingWindow


_limiters: Limiters | None = None


def limiters() -> Limiters:
    global _limiters
    if _limiters is None:
        s = get_settings()
        _limiters = Limiters(
            login_ip_email=SlidingWindow(s.login_max_failures, s.login_window_seconds),
            login_ip=SlidingWindow(s.login_ip_max_failures, 900),
            email_backoff=Backoff(s.login_max_failures, 1, s.login_backoff_max_s, 900),
            register_ip=SlidingWindow(s.register_per_hour, 3600),
            recognize_user=SlidingWindow(s.recognize_per_hour_user, 3600),
            recognize_ip=SlidingWindow(s.recognize_per_hour_ip, 3600),
            demo_writes_ip=SlidingWindow(s.demo_writes_per_hour, 3600),
            demo_writes=SlidingWindow(s.demo_writes_per_hour_total, 3600),
            guest_ip=SlidingWindow(s.guest_recognize_per_hour, 3600),
            guest_total=SlidingWindow(s.guest_recognize_per_hour_total, 3600),
        )
    return _limiters


def reset() -> None:
    """Forget everything (tests, and after settings change)."""
    global _limiters
    _limiters = None


def human_wait(seconds: int) -> str:
    if seconds < 60:
        return f"{seconds} s"
    minutes = math.ceil(seconds / 60)
    return "1 minute" if minutes == 1 else f"{minutes} minutes"


def too_many(retry: int, message: str) -> HTTPException:
    """429 with Retry-After (seconds) and a message a person can read."""
    return HTTPException(429, f"{message} Please try again in {human_wait(retry)}.", headers={"Retry-After": str(retry)})


def check(limiter: SlidingWindow, key: Hashable, message: str) -> None:
    """Raise 429 if `key` is over the limit; otherwise count this event."""
    retry = limiter.retry_after(key)
    if retry is not None:
        raise too_many(retry, message)
    limiter.hit(key)


def _valid_ip(value: str) -> str | None:
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None


def client_ip(request: Request) -> str:
    """The address to rate-limit on.

    Development (TRUST_PROXY unset): the socket address; forwarded headers are ignored.

    Production behind Render: Render's proxy *appends* the address that connected to it to
    X-Forwarded-For and keeps whatever the client sent on the left, so only the rightmost
    PROXY_HOPS-th entry can be trusted. Requests that came through the Vercel rewrite carry
    X-Proxy-Secret (set by Vercel, which also overwrites X-Forwarded-For with the real client);
    for those the entry one further left is the real visitor rather than Vercel's address.
    """
    s = get_settings()
    fallback = request.client.host if request.client else "unknown"
    if not s.trust_proxy:
        return fallback
    parts = [p for p in request.headers.get("x-forwarded-for", "").split(",") if p.strip()]
    hops = s.proxy_hops
    sent = request.headers.get("x-proxy-secret", "")
    if s.proxy_secret and sent and hmac.compare_digest(sent, s.proxy_secret):
        hops += 1
    if len(parts) < hops:
        hops = len(parts)
    if hops == 0:
        return fallback
    return _valid_ip(parts[-hops]) or fallback
