import os
from app import config


def test_production_toml_limit():
    os.environ.pop("PHOTOBOX_UPLOAD_MAX_MB", None)
    assert config.load("production")["upload"]["max_mb"] == 50


def test_env_override():
    os.environ["PHOTOBOX_UPLOAD_MAX_MB"] = "7"
    try:
        assert config.load("production")["upload"]["max_mb"] == 7
    finally:
        del os.environ["PHOTOBOX_UPLOAD_MAX_MB"]
