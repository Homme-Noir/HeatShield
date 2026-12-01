import pytest

from heatshield_api import Settings, SettingsError, create_app
from heatshield_api.settings import DEV_SERVICE_TOKEN, MIN_TOKEN_LENGTH


@pytest.mark.parametrize("token", ["", DEV_SERVICE_TOKEN, "x" * (MIN_TOKEN_LENGTH - 1)])
def test_production_refuses_missing_or_weak_token(token):
    with pytest.raises(SettingsError):
        create_app(Settings(database_url="sqlite://", env="production", service_token=token))


def test_production_accepts_strong_token():
    assert Settings(env="production", service_token="a-long-random-secret-123").validated().service_token


def test_development_fills_dev_token():
    assert Settings(env="development").validated().service_token == DEV_SERVICE_TOKEN


def test_from_env():
    s = Settings.from_env(
        {"HEATSHIELD_ENV": "development", "HEATSHIELD_DATABASE_URL": "sqlite://", "HEATSHIELD_SERVICE_TOKEN": "t"}
    )
    assert (s.env, s.database_url, s.service_token) == ("development", "sqlite://", "t")
    assert Settings.from_env({}).env == "production"


def test_settings_are_immutable():
    with pytest.raises(AttributeError):
        Settings().env = "development"


def test_docs_flag_from_env_and_default():
    assert Settings.from_env({}).docs_enabled is False
    assert Settings.from_env({"HEATSHIELD_API_DOCS": "1"}).docs_enabled is True
    assert Settings(env="production").docs_visible is False
    assert Settings(env="development").docs_visible is True
    assert Settings(env="production", docs_enabled=True).docs_visible is True
