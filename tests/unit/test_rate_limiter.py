"""Unit tests for the sliding-window rate limiter."""

import pytest

from app.core import rate_limiter as limiter_module
from app.core.rate_limiter import RateLimiter


def test_rate_limiter_allows_requests_up_to_limit():
    limiter = RateLimiter(limit=2, window_seconds=60)

    assert limiter.check("client-a") == (True, 1, 0)
    assert limiter.check("client-a") == (True, 0, 0)

    allowed, remaining, retry_after = limiter.check("client-a")
    assert allowed is False
    assert remaining == 0
    assert retry_after >= 1


def test_rate_limits_are_isolated_per_client():
    limiter = RateLimiter(limit=1, window_seconds=60)

    assert limiter.check("client-a")[0] is True
    assert limiter.check("client-b")[0] is True
    assert limiter.check("client-a")[0] is False


def test_expired_requests_leave_the_window(monkeypatch):
    current_time = [100.0]
    monkeypatch.setattr(limiter_module, "monotonic", lambda: current_time[0])
    limiter = RateLimiter(limit=1, window_seconds=10)

    assert limiter.check("client-a")[0] is True
    assert limiter.check("client-a")[0] is False

    current_time[0] = 111.0
    assert limiter.check("client-a") == (True, 0, 0)


@pytest.mark.parametrize(
    ("limit", "window"),
    [(0, 60), (1, 0), (-1, 10)],
)
def test_rate_limiter_rejects_invalid_configuration(limit, window):
    with pytest.raises(ValueError):
        RateLimiter(limit=limit, window_seconds=window)
