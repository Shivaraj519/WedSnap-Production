from app.core.rate_limit import RateLimiter


def test_allows_up_to_limit_then_blocks():
    limiter = RateLimiter(max_calls=3, window_seconds=60)
    assert [limiter.check("ip") for _ in range(4)] == [True, True, True, False]


def test_keys_are_independent():
    limiter = RateLimiter(max_calls=1, window_seconds=60)
    assert limiter.check("a") is True
    assert limiter.check("a") is False
    assert limiter.check("b") is True


def test_window_expires():
    now = [0.0]
    limiter = RateLimiter(max_calls=2, window_seconds=10, clock=lambda: now[0])
    assert limiter.check("ip") is True
    assert limiter.check("ip") is True
    assert limiter.check("ip") is False
    now[0] = 10.0
    assert limiter.check("ip") is True