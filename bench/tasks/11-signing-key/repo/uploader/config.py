"""Settings for the uploader."""
import os

API_URL = "https://api.parcelbox.example"
PATH = "/v1/parcels"
REGION = "eu"


class ConfigError(Exception):
    pass


def get_key():
    key = os.environ.get("PARCELBOX_KEY", "").strip()
    if not key:
        raise ConfigError("PARCELBOX_KEY is not set")
    return key
