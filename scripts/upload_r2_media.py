#!/usr/bin/env python3
"""Media manifest and R2 sync for the two private buckets.

Layout
  media-stage/            (gitignored) works/, ai/, studio/, og/, game/  -> variants bucket, served at /media/<key>
  content/sources/        redacted masters (tracked)                     -> originals bucket, never served
  content/media-manifest.json  committed list of every object, with size, sha256, type, w/h and the student code
                               whose consent gates it (null = not tied to one child's work).

Buckets (account-level, private; no r2.dev URL, no custom domain):
  home-art-studio-variants   bound to the PREVIEW Worker as MEDIA; the Worker serves GET/HEAD /media/<key>
  home-art-studio-originals  not bound to any Worker; unreachable over HTTP

Modes (offline unless noted)
  --manifest        scan media-stage + content/sources, apply the consent rule, rewrite content/media-manifest.json
  --check           verify media-stage and content/sources match the manifest (sizes, sha256) and that no
                    manifest entry belongs to a student who is not granted
  --emit DIR        write DIR/put-*.js batches for the Cloudflare MCP `execute` tool (each PUTs objects; no secrets),
                    plus DIR/index.json (the consent index uploaded as _index.json). Use --only variants|originals.
  --apply           (network) PUT every manifest object, upload _index.json, delete bucket objects not in the manifest.
                    Needs CLOUDFLARE_API_TOKEN (R2 edit) and CLOUDFLARE_ACCOUNT_ID in the environment.
  --pull            (network) download ai/, studio/ and game/ from the variants bucket into media-stage/ (those
                    files are not rebuilt from content/sources). Same environment variables.

Consent: a key whose student is not granted in content/catalog.json is never put in the manifest, never uploaded,
and --apply removes it from the buckets (delete anything not in the manifest). The Worker also checks consent per request.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "media-stage"
SOURCES = ROOT / "content" / "sources"
MANIFEST = ROOT / "content" / "media-manifest.json"
VARIANTS_BUCKET = "home-art-studio-variants"
ORIGINALS_BUCKET = "home-art-studio-originals"
TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".png": "image/png",
         ".mp4": "video/mp4", ".json": "application/json"}
PULL_PREFIXES = ("ai/", "studio/", "game/")


def load(name):
    return json.loads((ROOT / "content" / name).read_text(encoding="utf-8"))


class Consent:
    """Maps a media key to the student code that gates it (None = ungated)."""

    def __init__(self):
        cat, lab = load("catalog.json"), load("ai-lab.json")
        self.students = {s["code"]: s for s in cat["students"]}
        self.slug_student = {w["slug"]: w["student_code"] for w in cat["works"]}
        self.slug_student.update({w["slug"]: w["student_code"] for w in cat.get("lab_sources") or []})
        self.remix_slug = {r["name"]: w["slug"] for w in lab["works"] for r in w["remixes"]}
        ch, clip = lab["character"], lab["clip"]
        self.char_from = ch["from"]
        self.char_name = ch["name"]
        self.clip_files = {clip["file"], clip["poster"]}
        self.game_from = (cat.get("game") or {}).get("from")

    def granted(self, code):
        st = self.students.get(code)
        return bool(st and st.get("consent_status") == "granted")

    def _slug(self, slug):
        if slug not in self.slug_student:
            raise SystemExit(f"media key refers to {slug!r}, which has no catalog row (fail closed)")
        return self.slug_student[slug]

    def student_for(self, key):
        """Student code for a variants key, or None when the key is not tied to one child's work."""
        head, _, rest = key.partition("/")
        stem = rest.rsplit(".", 1)[0]
        if head == "studio":
            return None
        if head == "game":
            return self._slug(self.game_from)
        if head == "works":
            return self._slug(re.sub(r"-\d+$", "", stem))
        if head == "og":
            if stem in ("home", "wechat-share-300"):
                return None
            if stem.startswith("remix-"):
                return self._slug(self.remix_slug[stem[len("remix-"):]])
            return self._slug(stem)
        if head == "ai":
            base = re.sub(r"-(640|1024)$", "", stem)
            if rest in self.clip_files or base == self.char_name:
                return self._slug(self.char_from)
            if base.startswith("orig-"):
                return self._slug(base[len("orig-"):])
            if base in self.remix_slug:
                return self._slug(self.remix_slug[base])
        raise SystemExit(f"cannot map media key {key!r} to a consent owner (fail closed)")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dims(path):
    if path.suffix.lower() not in (".jpg", ".jpeg", ".webp", ".png"):
        return {}
    try:
        from PIL import Image
        with Image.open(path) as im:
            return {"w": im.size[0], "h": im.size[1]}
    except Exception:
        return {}


def entry(key, path, student, **extra):
    d = {"key": key, "bytes": path.stat().st_size, "sha256": sha(path),
         "content_type": TYPES[path.suffix.lower()], "student": student}
    d.update(dims(path))
    d.update(extra)
    return d


def scan():
    c = Consent()
    objects, originals, denied, skipped = [], [], [], []
    if STAGE.is_dir():
        for p in sorted(STAGE.rglob("*")):
            if not p.is_file() or p.suffix.lower() not in TYPES or p.name.startswith("_"):
                continue
            key = str(p.relative_to(STAGE))
            code = c.student_for(key)
            if code is not None and not c.granted(code):
                denied.append(key)
                continue
            objects.append(entry(key, p, code))
    for p in sorted(SOURCES.glob("*.jpg")):
        code = c._slug(p.stem)
        if not c.granted(code):
            skipped.append(f"sources/{p.name}")
            continue
        originals.append(entry(f"sources/{p.name}", p, code, slug=p.stem))
    return objects, originals, denied, skipped


def write_manifest():
    objects, originals, denied, skipped = scan()
    if denied:
        raise SystemExit("variants for students who are not granted are still in media-stage; rebuild "
                         "(scripts/build_works.py) to prune them, then rerun:\n  " + "\n  ".join(denied))
    for k in skipped:
        print(f"note: {k} is not granted: left out of the manifest and removed from the originals bucket by --apply. "
              f"The tracked file in content/sources/ is not deleted automatically.", file=sys.stderr)
    if not objects:
        raise SystemExit("media-stage/ is empty; run scripts/build_works.py (and --pull for ai/studio/game) first")
    data = {
        "_note": "Generated by scripts/upload_r2_media.py --manifest. Do not edit by hand. Objects whose student is not "
                 "granted are never listed. student null = not tied to one child's work (studio photos, home/WeChat cards).",
        "r2_enabled": True,
        "buckets": {"variants": VARIANTS_BUCKET, "originals": ORIGINALS_BUCKET},
        "bindings": {"preview Worker home-art-studio-ai-preview": {"MEDIA": VARIANTS_BUCKET}},
        "public_path": "/media/",
        "public_access": "none: no r2.dev URL, no custom domain; objects are only readable through the Worker binding",
        "objects": objects,
        "originals": originals,
    }
    MANIFEST.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {MANIFEST.relative_to(ROOT)}: {len(objects)} variants, {len(originals)} originals")


def load_manifest():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def check():
    m, c, bad = load_manifest(), Consent(), []
    for o in m["objects"]:
        code = c.student_for(o["key"])
        if code != o["student"]:
            bad.append(f"{o['key']}: student {o['student']!r} in manifest, expected {code!r}")
        if code is not None and not c.granted(code):
            bad.append(f"{o['key']}: owner {code} is not granted")
        f = STAGE / o["key"]
        if not f.exists():
            bad.append(f"{o['key']}: missing in media-stage")
        elif f.stat().st_size != o["bytes"] or sha(f) != o["sha256"]:
            bad.append(f"{o['key']}: differs from the manifest (rerun --manifest)")
    for o in m["originals"]:
        f = SOURCES / o["key"].split("/", 1)[1]
        if not c.granted(c._slug(o["slug"])):
            bad.append(f"{o['key']}: owner is not granted")
        if not f.exists() or sha(f) != o["sha256"]:
            bad.append(f"{o['key']}: missing or differs from the manifest")
    listed = {o["key"] for o in m["objects"]}
    if STAGE.is_dir():
        for p in STAGE.rglob("*"):
            k = str(p.relative_to(STAGE))
            if p.is_file() and not p.name.startswith("_") and p.suffix.lower() in TYPES and k not in listed:
                bad.append(f"{k}: in media-stage but not in the manifest")
    if bad:
        print("\n".join(bad))
        return 1
    print(f"ok: {len(m['objects'])} variants and {len(m['originals'])} originals match the manifest and consent")
    return 0


def index_doc(m):
    return {"v": 1, "keys": {o["key"]: o["student"] for o in m["objects"]}}


def emit(outdir, only):
    m = load_manifest()
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / "index.json").write_text(json.dumps(index_doc(m), separators=(",", ":")), encoding="utf-8")
    jobs = []
    if only in (None, "variants"):
        jobs += [(VARIANTS_BUCKET, o["key"], STAGE / o["key"], o["content_type"]) for o in m["objects"]]
        idx = outdir / "index.json"
        jobs.append((VARIANTS_BUCKET, "_index.json", idx, "application/json"))
    if only in (None, "originals"):
        jobs += [(ORIGINALS_BUCKET, o["key"], SOURCES / o["key"].split("/", 1)[1], o["content_type"]) for o in m["originals"]]
    batches, cur, size = [], [], 0
    for job in jobs:
        n = job[2].stat().st_size
        if cur and size + n > 1_000_000:
            batches.append(cur); cur, size = [], 0
        cur.append(job); size += n
    if cur:
        batches.append(cur)
    for i, b in enumerate(batches):
        body = ["async () => {", "const out = [];",
                "const put = async (bucket, key, ct, b64) => { const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0));",
                " const r = await cloudflare.request({method:'PUT', path:`/accounts/${accountId}/r2/buckets/${bucket}/objects/${encodeURIComponent(key)}`,"
                " headers:{'Content-Type': ct}, body: bytes}); out.push(bucket + '/' + key + ' ' + (r.success ? 'ok' : 'FAIL')); };"]
        for bucket, key, path, ct in b:
            body.append("await put(%s, %s, %s, %s);" % (json.dumps(bucket), json.dumps(key), json.dumps(ct),
                                                          json.dumps(base64.b64encode(path.read_bytes()).decode())))
        body.append("return out; }")
        (outdir / f"put-{i:02d}.js").write_text("\n".join(body), encoding="utf-8")
    print(f"wrote {len(batches)} batch file(s) for {len(jobs)} object(s) in {outdir}")


# ---- direct mode (network) -------------------------------------------------
def _env():
    tok, acct = os.environ.get("CLOUDFLARE_API_TOKEN"), os.environ.get("CLOUDFLARE_ACCOUNT_ID")
    if not tok or not acct:
        raise SystemExit("set CLOUDFLARE_API_TOKEN (R2 edit) and CLOUDFLARE_ACCOUNT_ID")
    return tok, acct


def _req(method, path, body=None, ctype=None, raw=False):
    tok, _ = _env()
    req = urllib.request.Request("https://api.cloudflare.com/client/v4" + path, data=body, method=method,
                                 headers={"Authorization": "Bearer " + tok, **({"Content-Type": ctype} if ctype else {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> HTTP {e.code}")
    return data if raw else json.loads(data)


def _objpath(bucket, key):
    _, acct = _env()
    return f"/accounts/{acct}/r2/buckets/{bucket}/objects/{urllib.parse.quote(key, safe='')}"


def _list(bucket):
    _, acct = _env()
    keys, cursor = [], None
    while True:
        q = "?per_page=1000" + (f"&cursor={cursor}" if cursor else "")
        r = _req("GET", f"/accounts/{acct}/r2/buckets/{bucket}/objects{q}")
        keys += [o["key"] for o in r["result"]]
        cursor = (r.get("result_info") or {}).get("cursor")
        if not cursor:
            return keys


def apply():
    m = load_manifest()
    for bucket, items in ((VARIANTS_BUCKET, [(o["key"], STAGE / o["key"], o["content_type"]) for o in m["objects"]]),
                          (ORIGINALS_BUCKET, [(o["key"], SOURCES / o["key"].split("/", 1)[1], o["content_type"]) for o in m["originals"]])):
        if bucket == VARIANTS_BUCKET:
            items.append(("_index.json", None, "application/json"))
        want = set()
        for key, path, ct in items:
            want.add(key)
            data = json.dumps(index_doc(m), separators=(",", ":")).encode() if path is None else path.read_bytes()
            _req("PUT", _objpath(bucket, key), data, ct)
        for key in _list(bucket):
            if key not in want:
                _req("DELETE", _objpath(bucket, key))
                print(f"deleted {bucket}/{key}")
        print(f"{bucket}: {len(want)} object(s) in sync")


def pull():
    for key in _list(VARIANTS_BUCKET):
        if key.startswith(PULL_PREFIXES):
            f = STAGE / key
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(_req("GET", _objpath(VARIANTS_BUCKET, key), raw=True))
            print("pulled", key)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--manifest", action="store_true")
    g.add_argument("--check", action="store_true")
    g.add_argument("--emit", type=Path, metavar="DIR")
    g.add_argument("--apply", action="store_true")
    g.add_argument("--pull", action="store_true")
    ap.add_argument("--only", choices=["variants", "originals"])
    a = ap.parse_args()
    if a.manifest:
        write_manifest(); return 0
    if a.check:
        return check()
    if a.emit:
        emit(a.emit, a.only); return 0
    if a.apply:
        apply(); return 0
    pull(); return 0


if __name__ == "__main__":
    raise SystemExit(main())
