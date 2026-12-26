import pytest
from pydantic import ValidationError

from app.core.config import DEV_AUDIT_HMAC_KEY, DEV_JWT_SECRET, Settings

OWN_SECRET = "wlasny-losowy-sekret-o-dlugosci-ponad-32-znaki"
OWN_AUDIT_KEY = "wlasny-losowy-klucz-audit-logu-ponad-32-znaki"


def _settings(**kw) -> Settings:
    # _env_file=None: test nie zależy od pliku .env na maszynie, na której działa.
    return Settings(_env_file=None, **kw)


def test_development_accepts_default_secret():
    assert _settings(app_env="development", jwt_secret=DEV_JWT_SECRET).jwt_secret == DEV_JWT_SECRET


def test_production_refuses_default_secret():
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        _settings(app_env="production", jwt_secret=DEV_JWT_SECRET, audit_hmac_key=OWN_AUDIT_KEY)


def test_production_refuses_default_audit_key():
    with pytest.raises(ValidationError, match="AUDIT_HMAC_KEY"):
        _settings(app_env="production", jwt_secret=OWN_SECRET)
    with pytest.raises(ValidationError, match="AUDIT_HMAC_KEY"):
        _settings(app_env="production", jwt_secret=OWN_SECRET, audit_hmac_key=DEV_AUDIT_HMAC_KEY)


def test_audit_key_must_be_long_enough():
    with pytest.raises(ValidationError):
        _settings(audit_hmac_key="krotki-klucz")


def test_production_accepts_own_secrets():
    settings = _settings(app_env="production", jwt_secret=OWN_SECRET, audit_hmac_key=OWN_AUDIT_KEY)
    assert settings.app_env == "production" and settings.audit_key == OWN_AUDIT_KEY.encode()
    assert OWN_AUDIT_KEY not in repr(settings)          # klucz nie trafia do logów przez repr


def test_unknown_environment_is_rejected():
    with pytest.raises(ValidationError):
        _settings(app_env="staging")


def test_default_environment_is_development():
    assert Settings.model_fields["app_env"].default == "development"
