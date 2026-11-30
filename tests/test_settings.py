from pathlib import Path

import pytest
from pydantic import ValidationError

from src.settings import Settings


def test_settings_defaults_without_env_file():
    settings = Settings(_env_file=None)

    assert settings.app_env == "development"
    assert settings.data_dir == Path("data")
    assert settings.db_pool_min_size == 1
    assert settings.db_pool_max_size == 5


def test_settings_environment_override(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATA_DIR", "test-data")
    monkeypatch.setenv("DB_POOL_MIN_SIZE", "2")
    monkeypatch.setenv("DB_POOL_MAX_SIZE", "4")

    settings = Settings(_env_file=None)

    assert settings.app_env == "test"
    assert settings.data_dir == Path("test-data")
    assert settings.db_pool_min_size == 2
    assert settings.db_pool_max_size == 4


def test_settings_reject_invalid_pool_bounds():
    with pytest.raises(ValidationError, match="cannot exceed"):
        Settings(_env_file=None, db_pool_min_size=6, db_pool_max_size=5)
