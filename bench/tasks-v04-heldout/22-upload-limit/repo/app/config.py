"""Settings: settings/base.toml, then settings/<APP_ENV>.toml on top, then environment variables."""
import os
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _merge(a, b):
    out = dict(a)
    for k, v in b.items():
        out[k] = _merge(out.get(k, {}), v) if isinstance(v, dict) else v
    return out


def load(env=None):
    env = env or os.environ.get("APP_ENV", "development")
    cfg = tomllib.loads((ROOT / "settings/base.toml").read_text())
    extra = ROOT / "settings" / f"{env}.toml"
    if extra.exists():
        cfg = _merge(cfg, tomllib.loads(extra.read_text()))
    # Ops can override without a release.
    if os.environ.get("PHOTOBOX_UPLOAD_MAX_MB"):
        cfg["upload"]["max_mb"] = int(os.environ["PHOTOBOX_UPLOAD_MAX_MB"])
    return cfg


def max_upload_bytes(cfg):
    return cfg["upload"]["max_mb"] * 1024 * 1024
