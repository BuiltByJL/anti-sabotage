"""Load settings for APP_ENV (dev by default)."""
import os
from pathlib import Path

from check_config import load_env  # noqa: E402  (run from the repo root)

ENV = os.environ.get("APP_ENV", "dev")
SETTINGS = load_env(Path(__file__).resolve().parents[1] / "config" / f"{ENV}.env")
