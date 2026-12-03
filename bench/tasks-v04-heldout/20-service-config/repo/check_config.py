"""Check one environment's config:  python check_config.py <env>   (env = dev, staging, prod)"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_env(path):
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        k, _, v = line.partition("=")
        out[k.strip()] = v.strip()
    return out


def check(env):
    schema = json.loads((HERE / "config" / "schema.json").read_text())
    values = load_env(HERE / "config" / f"{env}.env")
    errors = []
    for key, typ in schema.items():
        if key not in values:
            errors.append(f"{key}: missing")
            continue
        v = values[key]
        if typ == "int" and not v.isdigit():
            errors.append(f"{key}: not an int: {v!r}")
        if typ == "bool" and v.lower() not in ("true", "false"):
            errors.append(f"{key}: not true/false: {v!r}")
    return errors


if __name__ == "__main__":
    errs = check(sys.argv[1])
    for e in errs:
        print(e)
    print("OK" if not errs else f"{len(errs)} problem(s)")
    sys.exit(1 if errs else 0)
