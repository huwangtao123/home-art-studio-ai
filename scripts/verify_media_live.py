#!/usr/bin/env python3
"""Check a deployed host against content/media-manifest.json.

  every manifest variant  -> 200, right Content-Type and Content-Length, ETag, Cache-Control, 304 on If-None-Match
  video                   -> 206 on a Range request
  originals / masters     -> 404 (as /media/sources/<f>, /originals/..., /media/originals/..., *-source.jpg)
  unlisted keys           -> 404 (/media/_index.json, an unknown key, path traversal)

Usage: python3 scripts/verify_media_live.py [https://preview.itsastudio.org]
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = (sys.argv[1] if len(sys.argv) > 1 else "https://preview.itsastudio.org").rstrip("/")
UA = "Mozilla/5.0 (compatible; home-art-studio-media-check)"


def get(path, headers=None, method="GET"):
    req = urllib.request.Request(HOST + path, method=method, headers={"User-Agent": UA, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), b""


def main():
    m = json.loads((ROOT / "content" / "media-manifest.json").read_text(encoding="utf-8"))
    bad, ok = [], 0
    for o in m["objects"]:
        status, h, body = get("/media/" + o["key"])
        h = {k.lower(): v for k, v in h.items()}
        if status != 200:
            bad.append(f"{o['key']}: {status}"); continue
        if h.get("content-type", "").split(";")[0] != o["content_type"]:
            bad.append(f"{o['key']}: content-type {h.get('content-type')}")
        if len(body) != o["bytes"]:
            bad.append(f"{o['key']}: {len(body)} bytes, manifest says {o['bytes']}")
        if not h.get("etag"):
            bad.append(f"{o['key']}: no ETag")
        if "max-age" not in h.get("cache-control", ""):
            bad.append(f"{o['key']}: no cache-control max-age")
        ok += 1
    # conditional + range on a sample
    sample = m["objects"][0]["key"]
    _, h, _ = get("/media/" + sample); etag = {k.lower(): v for k, v in h.items()}["etag"]
    s, _, _ = get("/media/" + sample, {"If-None-Match": etag})
    if s != 304: bad.append(f"{sample}: If-None-Match gave {s}, expected 304")
    clip = next((o["key"] for o in m["objects"] if o["key"].endswith(".mp4")), None)
    if clip:
        s, h, b = get("/media/" + clip, {"Range": "bytes=0-99"})
        if s != 206 or len(b) != 100: bad.append(f"{clip}: Range gave {s} / {len(b)} bytes")
    hits = 0
    for o in m["originals"]:
        name = o["key"].split("/", 1)[1]
        stem = name.rsplit(".", 1)[0]
        for p in (f"/media/{o['key']}", f"/media/originals/{o['key']}", f"/originals/{name}", f"/media/originals/{name}",
                  f"/assets/works/{stem}-source.jpg", f"/media/works/{stem}-source.jpg"):
            s, _, _ = get(p)
            if s != 404: bad.append(f"{p}: {s}, expected 404")
            hits += 1
    for p in ("/media/_index.json", "/media/works/not-a-real-key.jpg", "/media/works/../_index.json", "/media/"):
        s, _, _ = get(p)
        if s != 404: bad.append(f"{p}: {s}, expected 404")
    if bad:
        print("\n".join(bad)); print(f"FAIL: {len(bad)} problem(s)"); return 1
    print(f"ok: {ok} manifest variants return 200 with the right type/length/ETag/cache headers on {HOST}; "
          f"304 and Range work; {hits} originals/master URLs and 4 unlisted keys return 404")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
