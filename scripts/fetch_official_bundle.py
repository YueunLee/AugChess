#!/usr/bin/env python3
"""Download public JS/CSS/image assets referenced by augmentchess.org.

This collector does not bypass authentication or execute remote JavaScript. It saves
source files and provenance for offline static analysis.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
from urllib.error import URLError, HTTPError
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

BASE = "https://augmentchess.org/"
IMPORT_RE = re.compile(r"""(?:\bfrom\s*|\bimport\s*(?:\(\s*)?)['\"]([^'\"]+\.(?:m?js)(?:\?[^'\"]*)?)['\"]""")
STRING_IMAGE_RE = re.compile(r"""['\"]([^'\"]+\.(?:webp|png|jpe?g|gif|svg|avif)(?:\?[^'\"]*)?)['\"]""", re.I)
CSS_URL_RE = re.compile(r"""url\(\s*['\"]?([^'\")]+)['\"]?\s*\)""", re.I)
SOURCEMAP_RE = re.compile(r"sourceMappingURL=([^\s*]+\.map)")
ALLOWED_EXT = {".js", ".mjs", ".map", ".css", ".webp", ".png", ".jpg", ".jpeg", ".gif", ".svg", ".avif"}

class Assets(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script" and a.get("src"):
            self.urls.append(a["src"])
        if tag == "link" and a.get("href"):
            rel = a.get("rel", "")
            if "stylesheet" in rel or "modulepreload" in rel or "preload" in rel:
                if "stylesheet" in rel or a.get("as") in (None, "script") or a["href"].endswith(".js"):
                    self.urls.append(a["href"])

def get(url: str, timeout: float) -> bytes:
    req = Request(url, headers={"User-Agent": "AugmentChessResearchCollector/1.0", "Accept": "*/*"})
    with urlopen(req, timeout=timeout) as resp:
        if resp.status != 200:
            raise RuntimeError(f"HTTP {resp.status} for {url}")
        return resp.read()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default="data/official_bundle_snapshot")
    ap.add_argument("--timeout", type=float, default=15)
    ap.add_argument("--max-assets", type=int, default=300)
    args = ap.parse_args()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    fetched_at = datetime.now(timezone.utc).isoformat()
    manifest = {"source": BASE, "fetched_at_utc": fetched_at, "assets": [], "complete": False, "notes": []}
    try:
        html = get(BASE, args.timeout)
    except (URLError, HTTPError, TimeoutError, OSError, RuntimeError) as e:
        print(f"Could not fetch public homepage: {e}", file=sys.stderr)
        print("No bundle was downloaded; no card extraction has been performed.", file=sys.stderr)
        manifest["notes"].append(f"homepage_fetch_failed: {e}")
        manifest["attempted_asset_count"] = 0
        manifest["downloaded_asset_count"] = 0
        (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 2

    (out / "homepage.html").write_bytes(html)
    parser = Assets()
    parser.feed(html.decode("utf-8", errors="replace"))
    todo = [urljoin(BASE, src) for src in parser.urls]
    discovered = set()
    count = 0
    while todo and count < args.max_assets:
        url = todo.pop(0)
        if url in discovered:
            continue
        discovered.add(url)
        parsed = urlparse(url)
        if parsed.netloc != urlparse(BASE).netloc:
            continue
        ext = Path(parsed.path).suffix.lower()
        if ext not in ALLOWED_EXT:
            continue
        try:
            body = get(url, args.timeout)
        except Exception as e:
            manifest["notes"].append(f"asset_fetch_failed: {url}: {e}")
            continue
        digest = sha256(body).hexdigest()
        name = Path(parsed.path).name or (digest[:16] + ext)
        local = out / (digest[:12] + "_" + name)
        local.write_bytes(body)
        count += 1
        manifest["assets"].append({"url": url, "file": str(local), "extension": ext,
                                   "bytes": len(body), "sha256": digest})
        source = body.decode("utf-8", errors="ignore")
        if ext in {".js", ".mjs"}:
            for rel in IMPORT_RE.findall(source):
                child = urljoin(url, rel)
                if child not in discovered:
                    todo.append(child)
            for rel in SOURCEMAP_RE.findall(source):
                child = urljoin(url, rel)
                if child not in discovered:
                    todo.append(child)
        if ext in {".js", ".mjs", ".css"}:
            for rel in STRING_IMAGE_RE.findall(source):
                child = urljoin(url, rel)
                if child not in discovered:
                    todo.append(child)
            if ext == ".css":
                for rel in CSS_URL_RE.findall(source):
                    if re.search(r"\.(?:webp|png|jpe?g|gif|svg|avif)(?:[?#]|$)", rel, re.I):
                        child = urljoin(url, rel)
                        if child not in discovered:
                            todo.append(child)

    manifest["complete"] = not todo and not any(n.startswith("asset_fetch_failed") for n in manifest["notes"])
    manifest["attempted_asset_count"] = len(discovered)
    manifest["downloaded_asset_count"] = count
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Downloaded {count} public assets to {out}")
    print(f"Manifest complete flag: {manifest['complete']}")
    if not manifest["complete"]:
        return 2
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
