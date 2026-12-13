from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from redis.exceptions import RedisError

from importlib import import_module

main_module = import_module("app.main")


class FakeRedis:
    def __init__(self, count=0, fail=False):
        self.count = count
        self.fail = fail
        self.expiry = None
        self.closed = False

    def ping(self):
        if self.fail:
            raise RedisError("Redis unavailable")

    def incr(self, key):
        self.count += 1
        return self.count

    def expire(self, key, seconds):
        self.expiry = seconds

    def close(self):
        self.closed = True


def test_generation_rate_limit_allows_first_ten_requests(monkeypatch):
    fake = FakeRedis()
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setattr(
        main_module.Redis,
        "from_url",
        lambda *args, **kwargs: fake,
    )
    request = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))

    for _ in range(10):
        main_module.enforce_generate_rate_limit(request)

    assert fake.count == 10
    assert fake.expiry == 60
    assert fake.closed


def test_generation_rate_limit_blocks_eleventh_request(monkeypatch):
    fake = FakeRedis(count=10)
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setattr(
        main_module.Redis,
        "from_url",
        lambda *args, **kwargs: fake,
    )
    request = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))

    with pytest.raises(HTTPException) as exc:
        main_module.enforce_generate_rate_limit(request)

    assert exc.value.status_code == 429
    assert fake.closed


def test_generation_rate_limit_fails_closed_without_redis(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    request = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))

    with pytest.raises(HTTPException) as exc:
        main_module.enforce_generate_rate_limit(request)

    assert exc.value.status_code == 503


def test_generation_rate_limit_fails_closed_when_redis_is_unavailable(monkeypatch):
    fake = FakeRedis(fail=True)
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setattr(
        main_module.Redis,
        "from_url",
        lambda *args, **kwargs: fake,
    )
    request = SimpleNamespace(client=SimpleNamespace(host="127.0.0.1"))

    with pytest.raises(HTTPException) as exc:
        main_module.enforce_generate_rate_limit(request)

    assert exc.value.status_code == 503
    assert fake.closed
