#!/usr/bin/env python3
"""Build the deploy directory for the HTFC World preservation mirror.

Architecture (Phase 2, 2026-12-04):
- `site/` holds the byte-faithful mirror of htfc-world.com and is NEVER
  modified by this script (verified: the build only reads from it).
- `dist/` is generated fresh on every build: a full copy of `site/`, plus
  the self-hosted Ruffle Flash emulator under `dist/_ruffle/`, plus one
  small loader snippet injected into the *copies* of the HTML pages.
  Serving stays 100% static on Cloudflare Pages, so static requests stay
  free/unlimited ($0/month) - no Worker invocation is involved.
- The snippet is wrapped in RUFFLE-INJECT markers so the audit
  (audit2.py) can strip exactly those bytes from a served page and prove
  the remainder is byte-identical to the original in `site/`.
- `extras/` holds OUR additions (never part of the original site): the
  mirror-notes page source. It is copied into `dist/` before injection,
  so the notes page receives the Ruffle loader like every other page
  (consistent treatment; harmless - it embeds no SWF). `failures.txt`
  (the documented origin-404 list) is also copied into `dist/` so the
  notes page can link it on-site.

Ruffle is pinned: see ruffle/package.json (version recorded in README).
Source: https://github.com/ruffle-rs/ruffle/releases (web-selfhosted zip).
"""
import hashlib
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(ROOT, "site")
RUFFLE_SRC = os.path.join(ROOT, "ruffle")
DIST = os.path.join(ROOT, "dist")

SNIPPET = (
    b"<!-- RUFFLE-INJECT-START (preservation layer, not original content - see README) -->\n"
    b"<script>window.RufflePlayer=window.RufflePlayer||{};"
    b"window.RufflePlayer.config={publicPath:\"/_ruffle/\",autoplay:\"on\","
    b"splashScreen:false,unmuteOverlay:\"hidden\",logLevel:\"error\"};</script>\n"
    b"<script src=\"/_ruffle/ruffle.js\"></script>\n"
    b"<!-- RUFFLE-INJECT-END -->\n"
)

HTML_EXTS = (".htm", ".html")


def inject(data: bytes) -> bytes:
    if b"RUFFLE-INJECT-START" in data:
        return data
    lower = data.lower()
    for tag in (b"</head>", b"</body>"):
        idx = lower.find(tag)
        if idx != -1:
            return data[:idx] + SNIPPET + data[idx:]
    return data + SNIPPET


def main() -> int:
    if os.path.exists(DIST):
        shutil.rmtree(DIST)
    # Fast copy: hardlink non-HTML files (never modified), real-copy HTML
    # files (the injection writes to those, and must never touch site/).
    for dirpath, _dirs, files in os.walk(SITE):
        rel = os.path.relpath(dirpath, SITE)
        dst_dir = os.path.join(DIST, rel) if rel != "." else DIST
        os.makedirs(dst_dir, exist_ok=True)
        for name in files:
            src = os.path.join(dirpath, name)
            dst = os.path.join(dst_dir, name)
            if name.lower().endswith(HTML_EXTS):
                shutil.copy2(src, dst)
            else:
                try:
                    os.link(src, dst)
                except OSError:
                    shutil.copy2(src, dst)
    # Ruffle assets (self-hosted, pinned)
    ruffle_dst = os.path.join(DIST, "_ruffle")
    shutil.copytree(RUFFLE_SRC, ruffle_dst)

    # Our additions (extras/ is NOT mirrored content): the mirror-notes
    # page, plus the failures list it links to. Copied before injection
    # below so the notes page gets the Ruffle loader like any other page.
    shutil.copy2(os.path.join(ROOT, "extras", "mirror-notes.html"),
                 os.path.join(DIST, "mirror-notes.html"))
    shutil.copy2(os.path.join(ROOT, "failures.txt"),
                 os.path.join(DIST, "failures.txt"))

    injected = 0
    html_files = 0
    total_files = 0
    for dirpath, _dirs, files in os.walk(DIST):
        if os.path.abspath(dirpath).startswith(ruffle_dst):
            continue
        for name in files:
            total_files += 1
            if name.lower().endswith(HTML_EXTS):
                html_files += 1
                path = os.path.join(dirpath, name)
                with open(path, "rb") as fh:
                    data = fh.read()
                new = inject(data)
                if new != data:
                    injected += 1
                    with open(path, "wb") as fh:
                        fh.write(new)
    manifest = {
        "snippet_sha256": hashlib.sha256(SNIPPET).hexdigest(),
        "snippet_bytes": len(SNIPPET),
        "html_files": html_files,
        "html_injected": injected,
        "site_files_copied": total_files,
        "ruffle_version": json.load(open(os.path.join(RUFFLE_SRC, "package.json")))["version"],
    }
    with open(os.path.join(ROOT, "build-manifest.json"), "w") as fh:
        json.dump(manifest, fh, indent=2)
    print(json.dumps(manifest, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
