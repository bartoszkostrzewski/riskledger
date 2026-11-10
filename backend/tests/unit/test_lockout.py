from datetime import datetime, timedelta, timezone

from app.identity.lockout import LockoutPolicy, LockoutState, after_failure, after_success, is_locked

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=timezone.utc)
POLICY = LockoutPolicy(max_attempts=3, lock_minutes=15)


def _fail(times: int, state: LockoutState = LockoutState(), now: datetime = NOW) -> LockoutState:
    for _ in range(times):
        state = after_failure(state, now, POLICY)
    return state


def test_failures_below_limit_only_count():
    state = _fail(2)
    assert state == LockoutState(failed_attempts=2, locked_until=None)
    assert not is_locked(state, NOW)


def test_reaching_limit_locks_for_configured_time():
    state = _fail(3)
    assert state.locked_until == NOW + timedelta(minutes=15)
    assert is_locked(state, NOW)
    assert is_locked(state, NOW + timedelta(minutes=14, seconds=59))
    assert not is_locked(state, NOW + timedelta(minutes=15))


def test_failures_during_lock_do_not_extend_it():
    locked = _fail(3)
    later = NOW + timedelta(minutes=10)
    assert after_failure(locked, later, POLICY) == locked


def test_counting_starts_from_zero_after_lock_expires():
    locked = _fail(3)
    after_expiry = NOW + timedelta(minutes=16)
    state = after_failure(locked, after_expiry, POLICY)
    assert state == LockoutState(failed_attempts=1, locked_until=None)


def test_success_resets_everything():
    assert after_success() == LockoutState()


def test_default_policy_is_ten_attempts_fifteen_minutes():
    assert LockoutPolicy() == LockoutPolicy(max_attempts=10, lock_minutes=15)
