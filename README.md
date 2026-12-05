# HTFC World — Preservation Mirror

An unofficial, fan-made **preservation mirror** of [htfc-world.com](https://www.htfc-world.com/) — *HTFC World*, the long-running home of cartoon match reports of Huddersfield Town AFC.

## Why this exists

HTFC World was online for 27 years. On 3 December 2026 its owner announced the site would go offline within 10 days (it had not been updated in 7 years). To keep 27 years of Huddersfield Town cartoon match reports, cartoons and fanzine history publicly accessible, the complete static site was mirrored on 3–4 December 2026 and re-hosted here, unchanged.

- **Live mirror:** https://htfc-world-mirror.pages.dev/
- **About the mirror (on the site itself):** https://htfc-world-mirror.pages.dev/mirror-notes — a standalone page we added (the only page that is ours, not the original's) explaining the mirror and calling out the known gaps below
- **Original site:** https://www.htfc-world.com/ (announced shutdown December 2026)
- **Original author / owner:** HTFC World — [@htfcworld on X](https://x.com/htfcworld)

This is a preservation project only. All content remains the copyright of its original creators. No content has been edited: pages, images and paths are byte-for-byte copies of the originals, so old deep links (for example `/reports/Bradford7/bradford060813.htm`) resolve at the same paths on the mirror. If you are the rights holder and would like anything changed or removed, please open an issue.

## What's in the mirror

- 13,708 files, 889,129,316 bytes (~848 MiB), crawled 2026-12-04 (a first crawl of 13,259 files was completed by a QA audit the same day, which found and added 449 more origin files)
- 1,044 HTML pages, 919 Flash cartoons (swf), plus the original images, screensavers, sounds and feed
- 225 report directories under `/reports/`

Known gaps (dead on the original too, verified live at crawl time):

- 505 URLs returned 404 on the original site (mostly cartoon title images the original pages link to but which were already missing)
- The old phpBB2 forum (`/phpBB2/`) returns 403 and is dynamic; it could not be statically mirrored
- Links embedded inside Flash (SWF) files were not followed

Full list: [failures.txt](failures.txt) — also served on the site itself at https://htfc-world-mirror.pages.dev/failures.txt and linked from the [mirror-notes page](extras/mirror-notes.html) (source in `extras/`, copied into the deploy output by `build.py`; `site/` itself is never touched).

## How it was made

`crawler.py` — a small parallel BFS crawler (Python + curl) that follows internal links on `htfc-world.com` / `www.htfc-world.com` only and saves every resource at its original path. One quirk: the origin serves a "Verifying Your Connection" bot-check page to browser-like user agents, so the crawler uses a plain `curl` user agent, which the origin serves normally.

## The Flash layer (Phase 2, 2026-12-04) — Ruffle

Modern browsers cannot play Flash, so the mirror adds [Ruffle](https://ruffle.rs), the open-source Flash Player emulator (Rust/WebAssembly), so all 919 SWF cartoons play in-browser again.

- **Pinned, self-hosted build:** `@ruffle-rs/ruffle` **0.9.0-nightly.2026.12.3** (official `ruffle-nightly-2026_12_03-web-selfhosted.zip`, sha256 `716d62e3c261833c6ae3f3b15910aa3e4bd36965e9fc5a2c3b6a139fc077fbff`), vendored in [`ruffle/`](ruffle/) under its dual MIT / Apache-2.0 licenses (license files included). No CDN is used at runtime.
- **Originals stay byte-faithful:** files in [`site/`](site/) are never edited. `build.py` generates the deploy directory `dist/` from `site/`, copies Ruffle to `dist/_ruffle/`, and injects one small marked loader snippet (342 bytes: config `autoplay:"on"`, `splashScreen:false`, `unmuteOverlay:"hidden"`, plus the `ruffle.js` script tag) into the *copies* of the HTML pages only. The snippet is wrapped in `RUFFLE-INJECT-START/END` markers; `audit2.py` strips exactly those bytes from served pages and proves the rest is byte-identical to the originals in `site/`.
- **Still $0/month:** serving remains 100% static Cloudflare Pages — no Worker code runs per request, so static requests stay free/unlimited.

## Hosting

Static hosting on Cloudflare Pages:

```sh
python3 build.py
npx wrangler pages deploy dist --project-name htfc-world-mirror
```

`wrangler.toml` points Pages at the generated `dist/` directory (git-ignored; rebuild it with `build.py`).

## Audits

- `make_manifest.py` — sha256 manifest of every file in `site/` (`manifest.json`).
- `audit_links2.py` — link audit over `site/`: every internal reference must resolve to a mirrored file or a documented origin-404 in `failures.txt`.
- `audit2.py` — live audit: every served HTML page must equal its `site/` original after stripping the Ruffle snippet; non-HTML sample must be byte-identical; every SWF must return 200; a sample is compared against the live origin.
