#!/usr/bin/env python3
"""Build manifest.json: {relpath: {size, sha256}} for every file in site/."""
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, "site")

manifest = {}
for dirpath, _dirs, files in os.walk(SITE):
    for name in files:
        path = os.path.join(dirpath, name)
        rel = os.path.relpath(path, SITE).replace(os.sep, "/")
        h = hashlib.sha256()
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
        manifest[rel] = {"size": os.path.getsize(path), "sha256": h.hexdigest()}
out = os.path.join(ROOT, "manifest.json")
with open(out, "w") as fh:
    json.dump(manifest, fh, indent=1, sort_keys=True)
total = sum(v["size"] for v in manifest.values())
print(f"{len(manifest)} files, {total} bytes -> {out}")
sys.exit(0)
