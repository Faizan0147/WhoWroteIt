from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.rate_limit import RateLimiter, make_rate_limit


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_blocks_after_limit():
    lim = RateLimiter(max_requests=50, window=60, clock=FakeClock())
    assert all(lim.check("u1")[0] for _ in range(50))
    allowed, retry = lim.check("u1")
    assert not allowed and retry > 0


def test_users_are_independent():
    lim = RateLimiter(max_requests=2, window=60, clock=FakeClock())
    lim.check("a"); lim.check("a")
    assert not lim.check("a")[0]
    assert lim.check("b")[0]


def test_window_resets():
    clock = FakeClock()
    lim = RateLimiter(max_requests=2, window=60, clock=clock)
    lim.check("a"); lim.check("a")
    assert not lim.check("a")[0]
    clock.t = 61
    assert lim.check("a")[0]


def _client(max_requests):
    lim = RateLimiter(max_requests=max_requests, window=60, clock=FakeClock())
    app = FastAPI(dependencies=[Depends(make_rate_limit(lim))])

    @app.get("/ping")
    def ping():
        return {"ok": True}

    return TestClient(app)


def test_endpoint_returns_429_with_message():
    c = _client(3)
    assert [c.get("/ping").status_code for _ in range(3)] == [200, 200, 200]
    r = c.get("/ping")
    assert r.status_code == 429
    assert "Retry-After" in r.headers
    assert "Too many requests" in r.json()["detail"]


def test_different_tokens_have_separate_limits():
    c = _client(1)
    assert c.get("/ping", headers={"Authorization": "Bearer A"}).status_code == 200
    assert c.get("/ping", headers={"Authorization": "Bearer A"}).status_code == 429
    assert c.get("/ping", headers={"Authorization": "Bearer B"}).status_code == 200