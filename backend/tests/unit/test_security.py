from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.identity import security

SECRET = "test-secret-that-is-at-least-32-bytes-long"
OTHER_SECRET = "another-secret-that-is-also-32-bytes-long!"


def _token(**kw):
    params = {"role": "admin", "secret": SECRET, "algorithm": "HS256", "expires_minutes": 60} | kw
    return security.create_access_token("42", **params)


def test_password_hash_roundtrip():
    h = security.hash_password("correct-horse-battery-staple")
    assert h.startswith("$argon2id$")
    assert security.verify_password("correct-horse-battery-staple", h)
    assert not security.verify_password("wrong-password-123", h)


def test_same_password_gives_different_hashes():
    # Sól jest losowa, więc identyczne hasła nie dają identycznych hashy.
    assert security.hash_password("same-password-123") != security.hash_password("same-password-123")


def test_verify_against_missing_or_unknown_hash_is_false():
    assert security.verify_password("anything-123456", None) is False
    assert security.verify_password("anything-123456", "not-a-real-hash") is False


def test_token_roundtrip():
    claims = security.decode_access_token(_token(), secret=SECRET, algorithm="HS256")
    assert claims["sub"] == "42"
    assert claims["role"] == "admin"


def test_token_lifetime_matches_setting():
    now = datetime(2026, 1, 1, 8, 0, tzinfo=timezone.utc)
    token = _token(expires_minutes=480, now=now)
    claims = jwt.decode(token, SECRET, algorithms=["HS256"], options={"verify_exp": False})
    assert claims["exp"] - claims["iat"] == 8 * 3600


def test_expired_token_is_rejected():
    token = _token(now=datetime.now(timezone.utc) - timedelta(hours=2), expires_minutes=60)
    with pytest.raises(security.InvalidTokenError):
        security.decode_access_token(token, secret=SECRET, algorithm="HS256")


def test_token_signed_with_other_secret_is_rejected():
    with pytest.raises(security.InvalidTokenError):
        security.decode_access_token(_token(secret=OTHER_SECRET), secret=SECRET, algorithm="HS256")


def test_tampered_token_is_rejected():
    header, payload, signature = _token().split(".")
    # Podmiana musi faktycznie zmienić podpis (gdyby kończył się na „AA”, test niczego by nie sprawdził).
    suffix = "BB" if signature.endswith("AA") else "AA"
    tampered = f"{header}.{payload}.{signature[:-2]}{suffix}"
    with pytest.raises(security.InvalidTokenError):
        security.decode_access_token(tampered, secret=SECRET, algorithm="HS256")


def test_unsigned_alg_none_token_is_rejected():
    forged = jwt.encode({"sub": "1", "iat": 0, "exp": 9999999999}, key=None, algorithm="none")
    with pytest.raises(security.InvalidTokenError):
        security.decode_access_token(forged, secret=SECRET, algorithm="HS256")
