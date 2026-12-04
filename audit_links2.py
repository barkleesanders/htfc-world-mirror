#!/usr/bin/env python3
"""Audit #2 (c): link audit re-run over site/ (local, no network).

Same extraction family as the Phase-1 QA audit: href/src/background/action/
data/dynsrc/lowsrc attributes, <param name=movie>, meta-refresh, CSS url().
Internal refs are resolved case-sensitively against the mirror file set.
A broken internal target is 'explained' if it is recorded in failures.txt
(origin-404, incl. the origin's backslash form) — anything else is reported
as mirror-caused and fails the audit (exit 1).
"""
import json
import os
import re
import sys
import urllib.parse

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, "site")

ATTR = re.compile(rb'''(?<![-\w])(?:href|src|background|action|data|dynsrc|lowsrc)\s*=\s*["']([^"']+)["']''', re.I)
PARAM = re.compile(rb'''<param[^>]+name\s*=\s*["']?movie["']?[^>]*value\s*=\s*["']([^"']+)["']''', re.I)
REFRESH = re.compile(rb'''<meta[^>]+http-equiv\s*=\s*["']?refresh["']?[^>]*content\s*=\s*["'][^"']*url=([^"']+)["']''', re.I)
CSSURL = re.compile(rb'''url\(\s*['"]?([^)'"]+)['"]?\s*\)''', re.I)

files = set()
for dirpath, _dirs, names in os.walk(SITE):
    for n in names:
        files.add(os.path.relpath(os.path.join(dirpath, n), SITE).replace(os.sep, "/"))

failures = set()
for line in open(os.path.join(ROOT, "failures.txt"), encoding="utf-8", errors="replace"):
    parts = line.rstrip("\n").split("\t")
    url = parts[-1].strip()
    m = re.match(r"(?i)^https?://(www\.)?htfc-world\.com/", url)
    if m:
        url = url[m.end():]
    failures.add(urllib.parse.unquote(url).replace("\\", "/").lstrip("/"))

stats = {"refs": 0, "internal": 0, "ok": 0, "origin404": 0}
unexplained = {}
for rel in sorted(f for f in files if f.lower().endswith((".htm", ".html"))):
    data = open(os.path.join(SITE, rel), "rb").read()
    refs = [m.group(1) for m in ATTR.finditer(data)]
    refs += [m.group(1) for m in PARAM.finditer(data)]
    refs += [m.group(1) for m in REFRESH.finditer(data)]
    refs += [m.group(1) for m in CSSURL.finditer(data)]
    base_dir = os.path.dirname(rel)
    for raw in refs:
        stats["refs"] += 1
        ref = raw.decode("utf-8", "replace").strip().strip("\t")
        if not ref or ref.startswith(("#", "javascript:", "mailto:", "data:")):
            continue
        if re.match(r"(?i)^https?://(www\.)?htfc-world\.com/", ref):
            target = urllib.parse.urlparse(ref).path.lstrip("/")
        elif re.match(r"(?i)^(https?:)?//", ref):
            continue  # external
        else:
            target = urllib.parse.urlparse(ref).path
            target = os.path.normpath(os.path.join(base_dir, target)).replace(os.sep, "/")
        target = urllib.parse.unquote(target).replace("\\", "/").lstrip("/")
        if target in ("", ".", "./"):
            continue  # query/anchor-only ref to the page itself
        stats["internal"] += 1
        if target in files:
            stats["ok"] += 1
        elif target in failures or target.replace("/", "\\") in failures:
            stats["origin404"] += 1
        else:
            unexplained.setdefault(target, []).append(rel)

report = {"stats": stats, "unexplained_targets": {k: v[:3] for k, v in sorted(unexplained.items())},
          "unexplained_count": len(unexplained)}
print(json.dumps(report, indent=2))
sys.exit(1 if unexplained else 0)
