#!/usr/bin/env python3
"""Parallel preservation crawler for htfc-world.com.
Uses curl subprocesses (proxy-aware in this environment; a non-browser UA
passes the site's bot check, browser UAs get a 'Verifying Your Connection' page).
BFS over internal links only, preserves original paths byte-for-byte.
"""
import os, re, subprocess, threading, urllib.parse
from concurrent.futures import ThreadPoolExecutor
from queue import Queue

BASE = os.environ.get("HTFC_BASE", os.path.expanduser("~/workspace/htfc-world-mirror"))
ROOT = os.path.join(BASE, "site_raw")
HOSTS = {"www.htfc-world.com", "htfc-world.com"}
START = "https://www.htfc-world.com/"
UA = "curl/8.5.0"
BOTWALL = b"Verifying Your Connection"

os.makedirs(ROOT, exist_ok=True)
seen = set(); seen_lock = threading.Lock()
failures = []; fail_lock = threading.Lock()
stats = {"ok": 0, "bytes": 0}; stats_lock = threading.Lock()
q = Queue()

def local_path(url):
    p = urllib.parse.urlparse(url)
    path = urllib.parse.unquote(p.path)
    if path == "" or path.endswith("/"):
        path += "index.html"
    if p.query:
        path += "?" + p.query
    return os.path.join(ROOT, path.lstrip("/"))

def enqueue(url):
    url = url.split("#")[0]
    if not url:
        return
    p = urllib.parse.urlparse(url)
    if p.scheme not in ("http", "https"):
        return
    if p.netloc.lower() not in HOSTS:
        return
    url = urllib.parse.urlunparse(("https", "www.htfc-world.com", p.path or "/", "", p.query, ""))
    with seen_lock:
        if url in seen:
            return
        seen.add(url)
    q.put(url)

LINK_RE = re.compile(r'''(?:href|src|background|action)\s*=\s*["']?([^"'\s>]+)''', re.I)
CSS_RE = re.compile(r'''url\(\s*["']?([^)"']+)''', re.I)

def fetch(url):
    dest = local_path(url)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    code = "000"
    for attempt in range(3):
        r = subprocess.run(["curl", "-s", "-L", "--max-time", "60", "-A", UA,
                            "-w", "\n%{http_code} %{content_type}", "-o", tmp, url],
                           capture_output=True, text=True)
        out = r.stdout.strip().split("\n")
        last = out[-1] if out else ""
        parts = last.split(" ", 1)
        code = parts[0] if parts else "000"
        ctype = parts[1] if len(parts) > 1 else ""
        if code == "200":
            with open(tmp, "rb") as f:
                data = f.read()
            if BOTWALL in data[:2000]:
                continue
            os.replace(tmp, dest)
            with stats_lock:
                stats["ok"] += 1; stats["bytes"] += len(data)
            low = url.lower()
            if "text/html" in ctype or low.endswith((".htm", ".html", "/")):
                text = data.decode("iso-8859-1", errors="ignore")
                for m in LINK_RE.findall(text):
                    enqueue(urllib.parse.urljoin(url, m))
                for m in CSS_RE.findall(text):
                    enqueue(urllib.parse.urljoin(url, m))
            elif low.endswith(".css"):
                text = data.decode("iso-8859-1", errors="ignore")
                for m in CSS_RE.findall(text):
                    enqueue(urllib.parse.urljoin(url, m))
            return
        elif code in ("404", "410", "403"):
            with fail_lock:
                failures.append((url, code))
            if os.path.exists(tmp):
                os.remove(tmp)
            return
    with fail_lock:
        failures.append((url, "failed-after-retries code=" + code))
    if os.path.exists(tmp):
        os.remove(tmp)

def worker():
    while True:
        url = q.get()
        if url is None:
            q.task_done()
            break
        try:
            fetch(url)
        except Exception as e:
            with fail_lock:
                failures.append((url, "exc:" + str(e)))
        q.task_done()

enqueue(START)
with ThreadPoolExecutor(max_workers=12) as ex:
    futs = [ex.submit(worker) for _ in range(12)]
    q.join()
    for _ in range(12):
        q.put(None)
    for f in futs:
        f.result()

with open(os.path.join(BASE, "failures.txt"), "w") as f:
    for u, c in sorted(failures):
        f.write(f"{c}\t{u}\n")
print(f"DONE ok={stats['ok']} bytes={stats['bytes']} seen={len(seen)} failures={len(failures)}", flush=True)
