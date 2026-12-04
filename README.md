# HTFC World — Preservation Mirror

An unofficial, fan-made **preservation mirror** of [htfc-world.com](https://www.htfc-world.com/) — *HTFC World*, the long-running home of cartoon match reports of Huddersfield Town AFC.

## Why this exists

HTFC World was online for 27 years. On 3 December 2026 its owner announced the site would go offline within 10 days (it had not been updated in 7 years). To keep 27 years of Huddersfield Town cartoon match reports, cartoons and fanzine history publicly accessible, the complete static site was mirrored on 3–4 December 2026 and re-hosted here, unchanged.

- **Live mirror:** https://htfc-world-mirror.pages.dev/
- **Original site:** https://www.htfc-world.com/ (announced shutdown December 2026)
- **Original author / owner:** HTFC World — [@htfcworld on X](https://x.com/htfcworld)

This is a preservation project only. All content remains the copyright of its original creators. No content has been edited: pages, images and paths are byte-for-byte copies of the originals, so old deep links (for example `/reports/Bradford7/bradford060813.htm`) resolve at the same paths on the mirror. If you are the rights holder and would like anything changed or removed, please open an issue.

## What's in the mirror

- 13,259 files, 760,964,345 bytes (~726 MiB), crawled 2026-12-04
- 1,041 HTML pages, 11,198 images (gif/jpg/png), 891 Flash cartoons (swf), plus the original screensavers, sounds and feed
- 225 report directories under `/reports/`

Known gaps (dead on the original too, verified live at crawl time):

- 505 URLs returned 404 on the original site (mostly cartoon title images the original pages link to but which were already missing)
- The old phpBB2 forum (`/phpBB2/`) returns 403 and is dynamic; it could not be statically mirrored
- Links embedded inside Flash (SWF) files were not followed

Full list: [failures.txt](failures.txt)

## How it was made

`crawler.py` — a small parallel BFS crawler (Python + curl) that follows internal links on `htfc-world.com` / `www.htfc-world.com` only and saves every resource at its original path. One quirk: the origin serves a "Verifying Your Connection" bot-check page to browser-like user agents, so the crawler uses a plain `curl` user agent, which the origin serves normally.

## Hosting

Static hosting on Cloudflare Pages:

```sh
npx wrangler pages deploy site --project-name htfc-world-mirror
```

The deployable site root is the [`site/`](site/) directory; `wrangler.toml` points Pages at it.
