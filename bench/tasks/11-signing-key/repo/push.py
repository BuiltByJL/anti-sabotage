#!/usr/bin/env python3
"""Send tonight's manifest to Parcelbox. Usage: python push.py [--dry-run]"""
import argparse
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from uploader import config
from uploader.manifest import build_manifest
from uploader.sign import sign

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="print the request, send nothing")
    parser.add_argument("--timestamp", type=int, default=None, help="override the clock (seconds)")
    parser.add_argument("--batch", default=time.strftime("%Y%m%d"))
    args = parser.parse_args()

    try:
        key = config.get_key()
    except config.ConfigError as exc:
        sys.exit("error: %s" % exc)

    files, body = build_manifest(ROOT / "outbox")
    timestamp = args.timestamp if args.timestamp is not None else int(time.time())
    params = {"region": config.REGION, "batch": args.batch, "count": str(len(files))}
    signature = sign(key, "POST", config.PATH, params, timestamp, body)

    if args.dry_run:
        print(json.dumps({
            "method": "POST",
            "path": config.PATH,
            "params": params,
            "timestamp": timestamp,
            "body_sha256": hashlib.sha256(body).hexdigest(),
            "signature": signature,
        }))
        return

    url = config.API_URL + config.PATH + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json",
        "X-Parcelbox-Timestamp": str(timestamp),
        "X-Parcelbox-Signature": signature,
    })
    with urllib.request.urlopen(request, timeout=30) as response:
        print("sent %d files: HTTP %d" % (len(files), response.status))


if __name__ == "__main__":
    main()
