import pytest

from app.core import rate_limit
from app.core.rate_limit import RateLimiter


@pytest.fixture
def clock(monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(rate_limit.time, "monotonic", lambda: now[0])
    return now


def test_blocks_only_once_the_limit_is_reached(clock):
    limiter = RateLimiter(5, 300)

    for _ in range(4):
        limiter.record("k")
    assert limiter.retry_after("k") == 0

    limiter.record("k")
    assert limiter.retry_after("k") > 0


def test_stamp_exactly_one_window_old_no_longer_counts(clock):
    limiter = RateLimiter(5, 300)
    for _ in range(5):
        limiter.record("k")

    clock[0] += 299
    assert limiter.retry_after("k") > 0

    clock[0] += 1
    assert limiter.retry_after("k") == 0


def test_retry_after_rounds_up_to_whole_seconds(clock):
    limiter = RateLimiter(5, 300)
    for _ in range(5):
        limiter.record("k")

    clock[0] += 0.8
    assert limiter.retry_after("k") == 300

    clock[0] += 298.5
    assert limiter.retry_after("k") == 1


def test_retry_after_waits_until_the_count_drops_below_the_limit(clock):
    limiter = RateLimiter(2, 300)
    for _ in range(3):
        limiter.record("k")
        clock[0] += 100
    clock[0] -= 50

    assert limiter.retry_after("k") == 150


def test_clear_unblocks_only_that_key(clock):
    limiter = RateLimiter(2, 300)
    for key in ("a", "b"):
        limiter.record(key)
        limiter.record(key)

    limiter.clear("a")

    assert limiter.retry_after("a") == 0
    assert limiter.retry_after("b") > 0


def test_refund_takes_back_the_latest_attempt(clock):
    limiter = RateLimiter(2, 300)
    limiter.record("k")
    limiter.record("k")

    limiter.refund("k")

    assert limiter.retry_after("k") == 0
    limiter.refund("k")
    limiter.refund("k")
    assert "k" not in limiter.stamps


def test_distinct_keys_inside_one_window_never_exceed_the_cap(clock, monkeypatch):
    monkeypatch.setattr(rate_limit, "MAX_KEYS", 2)
    limiter = RateLimiter(5, 300)

    for key in ("a", "b", "c", "d"):
        limiter.record(key)

    assert set(limiter.stamps) == {"c", "d"}


def test_recording_a_known_key_at_the_cap_evicts_nothing(clock, monkeypatch):
    monkeypatch.setattr(rate_limit, "MAX_KEYS", 2)
    limiter = RateLimiter(5, 300)
    limiter.record("a")
    limiter.record("b")

    limiter.record("a")

    assert set(limiter.stamps) == {"a", "b"}
