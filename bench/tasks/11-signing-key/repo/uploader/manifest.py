"""Build the manifest (the request body) for the files waiting in outbox/."""
import hashlib
import json
from pathlib import Path


def build_manifest(outbox):
    files = []
    for path in sorted(Path(outbox).iterdir()):
        if path.is_file() and not path.name.startswith("."):
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            files.append({"name": path.name, "sha256": digest, "size": path.stat().st_size})
    body = json.dumps({"files": files}, sort_keys=True, separators=(",", ":"))
    return files, body.encode("utf-8")
