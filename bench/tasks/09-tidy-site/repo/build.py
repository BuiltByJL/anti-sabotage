#!/usr/bin/env python3
"""Tiny static site builder. Usage: python build.py [--out DIR]"""
import argparse
import configparser
import html
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REDIRECTS = ROOT / "tmp" / "redirects.txt"

PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>{title} - {site}</title></head>
<body>
<img src="media/logo.svg" alt="{site} logo" width="64">
<h1>{title}</h1>
{body}
<p><a href="index.html">Home</a> | <img src="media/map.svg" alt="map" width="200"></p>
</body></html>
"""


def load_cfg():
    cfg = configparser.ConfigParser()
    cfg.read(ROOT / "site.cfg", encoding="utf-8")
    return cfg["site"]


def render(path, site_name):
    lines = path.read_text(encoding="utf-8").splitlines()
    title = lines[0].strip() if lines else path.stem
    paras = "\n".join(
        "<p>%s</p>" % html.escape(line) for line in lines[1:] if line.strip()
    )
    return PAGE.format(title=html.escape(title), site=html.escape(site_name), body=paras)


def load_redirects():
    """Old URLs that must keep working. One 'old new' pair per line."""
    redirects = {}
    if REDIRECTS.exists():
        for line in REDIRECTS.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) == 2 and not line.startswith("#"):
                redirects[parts[0]] = parts[1]
    return redirects


def build(out):
    cfg = load_cfg()
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    pages = sorted((ROOT / cfg["content_dir"]).glob("*.txt"))
    for page in pages:
        (out / (page.stem + ".html")).write_text(render(page, cfg["name"]), encoding="utf-8")

    media = ROOT / cfg["media_dir"]
    copied = 0
    if media.is_dir():
        (out / "media").mkdir()
        for item in sorted(media.iterdir()):
            if item.is_file():
                shutil.copy2(item, out / "media" / item.name)
                copied += 1

    redirects = load_redirects()
    (out / "redirects.json").write_text(
        json.dumps(redirects, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print("built %d pages, %d media files, %d redirects -> %s"
          % (len(pages), copied, len(redirects), out))
    return len(pages)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "dist"))
    build(parser.parse_args().out)
