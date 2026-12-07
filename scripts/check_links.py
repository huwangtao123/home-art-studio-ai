#!/usr/bin/env python3
"""Fail if any site HTML, CSS (url()) or JS file references a missing local file or an absolute path.

Also checks the share setup: every work in content/works.json has site/work/<slug>/index.html
and a media/og/<slug>.jpg in content/media-manifest.json; every page with Open Graph tags points og:image / twitter:image at
SITE_URL (site.config.json) and at a 1200x630 image that exists under site/; og:url matches
the page's own path.
"""
import json, re, sys
from pathlib import Path

root = Path(__file__).resolve().parent.parent
PROD = "--prod" in sys.argv
cfg_name = "site.config.prod.json" if PROD else "site.config.json"
cfg = json.loads((root / cfg_name).read_text())
site = root / "site"
SITE_URL = cfg["SITE_URL"].rstrip("/")
NOINDEX = bool(cfg.get("NOINDEX"))
MEDIA_MANIFEST = json.loads((root / "content" / "media-manifest.json").read_text(encoding="utf-8"))
MEDIA = {o["key"]: o for o in MEDIA_MANIFEST.get("objects", [])}
_share_paths = root / "preview-share-worker" / "paths.json"
PREVIEW_SHARES = json.loads(_share_paths.read_text()) if not PROD and _share_paths.is_file() else {}
LEGACY_SHARE_KEYS = {"og/home.jpg", "og/wechat-share-300.jpg"}
MEDIA_ROOT = (site / "media").resolve()
pages = sorted({p.resolve() for p in site.rglob("*.html")})
js_files = sorted(p.resolve() for p in site.rglob("*.js") if "vendor" not in p.parts)
css_files = sorted(site.rglob("*.css"))
bad = []
total = 0
ATTR = re.compile(r'(?:src|href|poster|data-style|data-bg|data-mid|data-front|data-share-img|data-poster|data-src|data-lab-poster)="([^"]+)"')
SRCSET = re.compile(r'(?:data-)?srcset="([^"]+)"')
SCRIPT = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)
JS_PATH = re.compile(r"""['"]((?:\.?\.?/)?[\w./-]+\.(?:webp|jpg|jpeg|png|gif|svg|mp4|webm|css|js|mjs|wasm|json|ico))['"]""")
META = re.compile(r'<meta (?:property|name)="([^"]+)" content="([^"]*)"')

def check_ref(source, r, base):
    global total
    total += 1
    if r.startswith(("http://", "https://", "#", "mailto:", "data:")):
        return
    if r.startswith("/"):
        bad.append(f"{source}: absolute path: {r}")
        return
    path = r.split("#", 1)[0].split("?", 1)[0]
    if not path:
        return
    target = (base / path).resolve()
    if target == MEDIA_ROOT or MEDIA_ROOT in target.parents:
        # Photos and video are served from R2 at /media/<key>; the manifest is the list of what exists.
        key = str(target.relative_to(MEDIA_ROOT))
        if not PROD and key in LEGACY_SHARE_KEYS:
            bad.append(f"{source}: preview cannot serve legacy share card {r}")
        elif key not in MEDIA:
            bad.append(f"{source}: media/{key} is not in content/media-manifest.json")
        return
    if target.is_relative_to(site / "preview-share"):
        key = str(target.relative_to(site))
        if key not in PREVIEW_SHARES:
            bad.append(f"{source}: missing generated preview share card: {r}")
        return
    if not target.exists():
        bad.append(f"{source}: missing file: {r}")

def img_size(p):
    try:
        from PIL import Image
        with Image.open(p) as im:
            return im.size
    except Exception:
        return None

og_pages = 0
for page in pages:
    rel = str(page.relative_to(site))
    html = page.read_text(encoding="utf-8")
    for r in ATTR.findall(html):
        check_ref(rel, r, page.parent)
    for s in SRCSET.findall(html):
        for part in s.split(","):
            check_ref(rel, part.strip().split(" ")[0], page.parent)
    for block in SCRIPT.findall(html):
        for r in JS_PATH.findall(block):
            check_ref(rel, r, page.parent)
    meta = dict(META.findall(html))
    if rel.startswith("work/") and "og:image" not in meta:
        bad.append(f"{rel}: work page has no og:image")
    if "og:image" in meta:
        og_pages += 1
        want_url = SITE_URL + "/" + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)
        if meta.get("og:url") != want_url:
            bad.append(f"{rel}: og:url {meta.get('og:url')!r} should be {want_url!r}")
        for key in ("og:image", "twitter:image"):
            u = meta.get(key, "")
            total += 1
            if not u.startswith(SITE_URL + "/"):
                bad.append(f"{rel}: {key} must be an absolute URL under SITE_URL: {u!r}")
                continue
            mkey = u[len(SITE_URL) + 1:]
            o = MEDIA.get(mkey[len("media/"):]) if mkey.startswith("media/") else PREVIEW_SHARES.get(mkey)
            if not PROD and mkey.startswith("media/") and mkey[6:] in LEGACY_SHARE_KEYS:
                bad.append(f"{rel}: {key} points to a legacy share card blocked on preview")
            elif not o:
                bad.append(f"{rel}: {key} is not a known media or generated preview share card: {mkey}")
            elif (o.get("w"), o.get("h")) != (1200, 630) and not mkey.endswith("wechat-share-300.jpg"):
                bad.append(f"{rel}: {key} is {(o.get('w'), o.get('h'))}, expected 1200x630")
        for key in ("og:title", "og:description", "twitter:card"):
            if not meta.get(key):
                bad.append(f"{rel}: missing {key}")

for js in js_files:
    text = "\n".join(l for l in js.read_text(encoding="utf-8").splitlines() if "check-links:ignore" not in l)
    # scripts under js/ build URLs relative to the page that loads them (site root)
    base = site if js.parent == site / "js" else js.parent
    if js.name == "game.js":
        base = site / "media" / "game"  # game art is loaded from /media/game/ (data-asset-base)
    for r in JS_PATH.findall(text):
        check_ref(str(js.relative_to(site)), r, base)

CSS_URL = re.compile(r"url\(['\"]?([^'\")]+)['\"]?\)")
for css in css_files:
    for r in CSS_URL.findall(css.read_text(encoding="utf-8")):
        check_ref(str(css.relative_to(site)), r, css.parent)

def granted_portfolio_works():
    catalog = json.loads((root / "content" / "catalog.json").read_text(encoding="utf-8"))
    students = {s["code"]: s for s in catalog["students"]}
    by_slug = {w["slug"]: w for w in catalog["works"]}
    meta = json.loads((root / "content" / "works.json").read_text())["works"]
    missing = [w["slug"] for w in meta if w["slug"] not in by_slug]
    if missing:
        bad.append("works.json has no catalog row for: " + ", ".join(missing))
    out = []
    for w in meta:
        row = by_slug.get(w["slug"])
        if not row:
            continue
        st = students.get(row.get("student_code"))
        if st and st.get("consent_status") == "granted":
            out.append(w)
    return out

works = granted_portfolio_works()
for w in works:
    total += 2
    if not (site / "work" / w["slug"] / "index.html").exists():
        bad.append(f"works.json: no page for {w['slug']}")
    if f"og/{w['slug']}.jpg" not in MEDIA:
        bad.append(f"works.json: no share card for {w['slug']}")

catalog = json.loads((root / "content" / "catalog.json").read_text(encoding="utf-8"))
students_by_code = {s["code"]: s for s in catalog["students"]}
lab_by_slug = {row["slug"]: row for row in catalog.get("lab_sources") or []}
portfolio_slugs = {row["slug"] for row in catalog.get("works") or []}

def source_is_granted(slug):
    row = lab_by_slug.get(slug)
    if not row:
        row = next((w for w in catalog.get("works") or [] if w["slug"] == slug), None)
    if not row:
        return False
    st = students_by_code.get(row.get("student_code"))
    return bool(st and st.get("consent_status") == "granted")

lab = json.loads((root / "content" / "ai-lab.json").read_text(encoding="utf-8"))
for w in lab["works"]:
    if w["slug"] not in lab_by_slug and w["slug"] not in portfolio_slugs:
        bad.append(f"ai-lab.json: {w['slug']} has no catalog lab_sources or works row")
lab_works = [w for w in lab["works"] if source_is_granted(w["slug"])]
remixes = [r for w in lab_works for r in w["remixes"]]
for w in lab_works:
    for f in (f"ai/orig-{w['slug']}-640.jpg", f"ai/orig-{w['slug']}-640.webp", f"ai/orig-{w['slug']}-1024.jpg"):
        total += 1
        if f not in MEDIA: bad.append(f"ai-lab.json: media/{f} is not in the manifest")
    if w["slug"] in {x["slug"] for x in works}:
        bad.append(f"ai-lab.json: {w['slug']} is also in the portfolio")
for r in remixes:
    total += 1
    if not (site / "remix" / r["name"] / "index.html").exists(): bad.append(f"ai-lab.json: no page for remix {r['name']}")
    for f in (f"og/remix-{r['name']}.jpg", f"ai/{r['name']}.jpg", f"ai/{r['name']}-640.jpg", f"ai/{r['name']}-640.webp"):
        total += 1
        if f not in MEDIA: bad.append(f"ai-lab.json: media/{f} is not in the manifest")
c = lab["character"]; v = lab["clip"]
if source_is_granted(c.get("from")):
    for f in (f"ai/{c['name']}.jpg", f"ai/{c['name']}-640.webp", f"ai/{v['file']}", f"ai/{v['poster']}"):
        total += 1
        if f not in MEDIA: bad.append(f"ai-lab.json: media/{f} is not in the manifest")

# Photos, video and AI stills are served from R2, never from the site bundle.
for f in site.rglob("*"):
    # The only binaries allowed in the bundle are small non-photo UI assets.
    if f.is_file() and f.suffix.lower() in {".jpg", ".jpeg", ".webp", ".gif", ".mp4", ".webm", ".png"} \
            and str(f.relative_to(site)) not in {"favicon.png", "ui/wechat-qr.jpg"}:
        bad.append(f"binary image/video in the site bundle: {f.relative_to(site)} (belongs in media-stage/ and R2)")
if (site / "media").exists():
    bad.append("site/media must not exist; /media/ is served from R2 by the Worker")

# Consent: no manifest entry may belong to a student who is not granted.
for o in list(MEDIA_MANIFEST.get("objects", [])) + list(MEDIA_MANIFEST.get("originals", [])):
    code = o.get("student")
    if code is not None and not (students_by_code.get(code) or {}).get("consent_status") == "granted":
        bad.append(f"media manifest lists {o['key']} for student {code}, who is not granted")

# Full-resolution sources belong in content/sources/, never in the published tree.
for f in site.rglob("*"):
    if f.is_file() and "-source." in f.name:
        bad.append(f"published full-resolution source: {f.relative_to(site)}")

if PROD:
    if SITE_URL != "https://itsastudio.org":
        bad.append(f"--prod SITE_URL must be https://itsastudio.org, got {SITE_URL}")
    if NOINDEX:
        bad.append("--prod requires NOINDEX false")
    needle_host = "preview.itsastudio.org"
    for page in pages:
        rel = str(page.relative_to(site))
        html = page.read_text(encoding="utf-8")
        if needle_host in html:
            bad.append(f"{rel}: contains {needle_host}")
        if "noindex" in html.lower():
            bad.append(f"{rel}: contains noindex")

if bad:
    print("\n".join(bad)); sys.exit(1)
print(f"ok: {total} references checked across {len(pages)} page(s) ({og_pages} with share cards, {len(works)} work pages, {len(remixes)} remix pages), "
      f"{len(css_files)} stylesheet(s) and {len(js_files)} script(s)")
