#!/usr/bin/env python3
"""Audit #2 (Phase 2) — exact-mirror verification of the deployed site.

Runs anywhere with network access to the live mirror (fastest on the Mini).
Inputs:
  --manifest MANIFEST.json   {relpath: {"size": n, "sha256": "..."}} built
                             from site/ by make_manifest.py (the origin copy)
  --base URL                 live base (default https://htfc-world-mirror.pages.dev)
  --origin-sample N          also compare N sampled files against the origin
Checks:
  (b1) EVERY HTML page: fetch live, strip the exact Ruffle SNIPPET bytes
       (imported from build.py), sha256 must equal the local original.
  (b2) Non-HTML: sample (all wmv/exe/mid/xml + >=50 swf + random others,
       >=300 total): fetch live, sha256 must equal local.
  (d)  EVERY SWF: HEAD (fallback Range) must return 200/206.
  (a)  Origin sample: fetch the same paths from https://www.htfc-world.com
       with a plain curl UA, sha256 must equal local (origin-404s recorded
       in failures.txt are skipped).
Outputs a JSON report + prints a summary. Exit 1 on any unexplained diff.
"""
import argparse
import hashlib
import json
import random
import subprocess
import sys
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, ".")
from build import SNIPPET  # noqa: E402  (when run from the repo root)

UA = "curl/8.0"  # plain UA: origin bot-checks browser-like UAs


def fetch(url, method="GET", headers=None):
    # -L: Cloudflare Pages 308-redirects *.html URLs to their clean
    # (extensionless) URL serving the same file; follow to the content.
    cmd = ["curl", "-sL", "-A", UA, "--max-time", "60", "-o", "-", "-w", "\n%{http_code}"]
    if method == "HEAD":
        cmd[2:2] = []
        cmd = ["curl", "-s", "-A", UA, "--max-time", "30", "-I", url]
        out = subprocess.run(cmd, capture_output=True)
        first = out.stdout.decode("utf-8", "replace").splitlines()
        code = int(first[0].split()[1]) if first and len(first[0].split()) > 1 else 0
        return code, b""
    if headers:
        for k, v in headers.items():
            cmd += ["-H", f"{k}: {v}"]
    cmd.append(url)
    out = subprocess.run(cmd, capture_output=True)
    body = out.stdout
    nl = body.rfind(b"\n")
    try:
        code = int(body[nl + 1:].strip())
        return code, body[:nl]
    except ValueError:
        return 0, body


def q(path):
    return urllib.parse.quote(path, safe="/")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--base", default="https://htfc-world-mirror.pages.dev")
    ap.add_argument("--origin", default="https://www.htfc-world.com")
    ap.add_argument("--origin-sample", type=int, default=120)
    ap.add_argument("--out", default="audit2-report.json")
    args = ap.parse_args()

    manifest = json.load(open(args.manifest))
    paths = sorted(manifest)
    html = [p for p in paths if p.lower().endswith((".htm", ".html"))]
    swf = [p for p in paths if p.lower().endswith(".swf")]
    nonhtml = [p for p in paths if p not in set(html)]
    report = {"base": args.base, "totals": {"files": len(paths), "html": len(html), "swf": len(swf)}}

    # (b1) all HTML, strip snippet, compare
    def check_html(p):
        code, body = fetch(args.base + "/" + q(p))
        if code != 200:
            return p, f"HTTP {code}"
        stripped = body.replace(SNIPPET, b"", 1)
        if stripped == body:
            return p, "SNIPPET NOT FOUND in served page"
        if sha(stripped) != manifest[p]["sha256"]:
            return p, "HASH MISMATCH after strip"
        return p, None

    with ThreadPoolExecutor(max_workers=16) as ex:
        results = list(ex.map(check_html, html))
    bad = {p: e for p, e in results if e}
    report["html_all"] = {"checked": len(html), "ok": len(html) - len(bad), "bad": bad}
    print(f"(b1) HTML {len(html) - len(bad)}/{len(html)} ok", flush=True)

    # (b2) non-HTML sample >=300 incl. all wmv/exe/mid/xml + >=50 swf
    must = [p for p in nonhtml if p.lower().endswith((".wmv", ".exe", ".mid", ".xml"))]
    rng = random.Random(42)
    swf_sample = rng.sample(swf, 60)
    rest = [p for p in nonhtml if p not in set(must) and p not in set(swf_sample)]
    sample = must + swf_sample + rng.sample(rest, max(0, 320 - len(must) - len(swf_sample)))

    def check_bin(p):
        code, body = fetch(args.base + "/" + q(p))
        if code != 200:
            return p, f"HTTP {code}"
        if sha(body) != manifest[p]["sha256"]:
            return p, "HASH MISMATCH"
        return p, None

    with ThreadPoolExecutor(max_workers=16) as ex:
        results = list(ex.map(check_bin, sample))
    bad = {p: e for p, e in results if e}
    report["nonhtml_sample"] = {"checked": len(sample), "ok": len(sample) - len(bad), "bad": bad}
    print(f"(b2) non-HTML sample {len(sample) - len(bad)}/{len(sample)} ok", flush=True)

    # (d) all SWF live status
    def check_swf(p):
        code, _ = fetch(args.base + "/" + q(p), method="HEAD")
        if code == 200:
            return p, None
        code2, _ = fetch(args.base + "/" + q(p), headers={"Range": "bytes=0-0"})
        return p, (None if code2 in (200, 206) else f"HEAD {code} / Range {code2}")

    with ThreadPoolExecutor(max_workers=24) as ex:
        results = list(ex.map(check_swf, swf))
    bad = {p: e for p, e in results if e}
    report["swf_all_live"] = {"checked": len(swf), "ok": len(swf) - len(bad), "bad": bad}
    print(f"(d) SWF live {len(swf) - len(bad)}/{len(swf)} ok", flush=True)

    # (a) origin sample
    failures_txt = set()
    try:
        for line in open("failures.txt", encoding="utf-8", errors="replace"):
            failures_txt.add(line.strip().lstrip("/"))
    except FileNotFoundError:
        pass
    candidates = [p for p in paths if p not in failures_txt]
    osample = rng.sample(candidates, min(args.origin_sample, len(candidates)))

    def check_origin(p):
        code, body = fetch(args.origin + "/" + q(p))
        if code != 200:
            return p, f"origin HTTP {code}"
        if sha(body) != manifest[p]["sha256"]:
            return p, "ORIGIN HASH MISMATCH"
        return p, None

    with ThreadPoolExecutor(max_workers=12) as ex:
        results = list(ex.map(check_origin, osample))
    bad = {p: e for p, e in results if e}
    report["origin_sample"] = {"checked": len(osample), "ok": len(osample) - len(bad), "bad": bad}
    print(f"(a) origin sample {len(osample) - len(bad)}/{len(osample)} ok", flush=True)

    json.dump(report, open(args.out, "w"), indent=2)
    total_bad = sum(len(report[k]["bad"]) for k in ("html_all", "nonhtml_sample", "swf_all_live", "origin_sample"))
    print(f"TOTAL unexplained diffs: {total_bad}")
    return 1 if total_bad else 0


if __name__ == "__main__":
    sys.exit(main())
