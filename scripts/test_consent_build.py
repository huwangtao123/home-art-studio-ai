#!/usr/bin/env python3
"""Consent is applied at build time, including home/WeChat OG cards and AI lab sources.

Two cases, each in its own temp copy of the tree:

  1. Hero: flip student S11 (calico-cat-on-coral, the configured lab hero) to
     denied, then rebuild with --pages-only. That flag must still regenerate
     og/home.jpg and og/wechat-share-300.jpg. Both image hashes must change,
     the hero must fall back to a granted work (purple-cat-on-turquoise / S01),
     and the denied slug must be gone from site/.

  2. Lab: flip student S10 (three-cats-on-pink) to denied, then rebuild with
     --pages-only. The lab source, its remixes, the Hoodie character sheet and
     the clip must be gone. The other lab painting (calico-cat-on-coral / S11)
     may remain.
"""
from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

HERO_SLUG = "calico-cat-on-coral"
HERO_CODE = "S11"
HERO_FALLBACK = "purple-cat-on-turquoise"

LAB_SLUG = "three-cats-on-pink"
LAB_CODE = "S10"
LAB_FORBIDDEN = (
    "three-cats-on-pink",
    "three-cats-gouache",
    "three-cats-clay",
    "three-cats-riso",
    "hood-cat-sheet",
    "hood-cat-clip",
    "orig-three-cats",
)
LAB_ALLOWED = "calico-cat-on-coral"

OG_HOME = Path("media-stage/og/home.jpg")
OG_WECHAT = Path("media-stage/og/wechat-share-300.jpg")
HAVE_MEDIA = any((ROOT / "media-stage" / "studio").glob("*.jpg"))  # false in CI: photos live in R2, not in git


def collect_hits(dest: Path, needles: tuple[str, ...] | list[str] | str) -> list[str]:
    """Look for the needles in file names and text under site/ and media-stage/ of the temp copy."""
    if isinstance(needles, str):
        needles = (needles,)
    hits = []
    paths = [p for sub in ("site", "media-stage") if (dest / sub).is_dir() for p in (dest / sub).rglob("*")]
    for p in paths:
        if not p.is_file():
            continue
        rel = str(p.relative_to(dest))
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".woff", ".woff2", ".ico"}:
            if any(n in p.name for n in needles):
                hits.append(f"file: {rel}")
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for n in needles:
            if n in text:
                hits.append(f"text: {rel} ({n})")
                break
    return hits


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_tree() -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="consent-build-"))
    dest = tmp / "site-src"
    ignore = shutil.ignore_patterns(".git", "preview", "__pycache__", "node_modules", ".cache")
    shutil.copytree(ROOT, dest, ignore=ignore, symlinks=True)
    # Baseline build so the share cards exist (CI has no media-stage) and "before" hashes are real.
    r = rebuild(dest)
    if r.returncode != 0:
        sys.stderr.write(r.stdout + r.stderr)
        raise SystemExit("baseline rebuild failed")
    return dest


def deny_student(dest: Path, code: str) -> None:
    catalog_path = dest / "content" / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    found = False
    for st in catalog["students"]:
        if st["code"] == code:
            st["consent_status"] = "denied"
            found = True
    if not found:
        raise SystemExit(f"student {code} not in catalog")
    catalog_path.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")


def rebuild(dest: Path) -> subprocess.CompletedProcess:
    cmd = [sys.executable, str(dest / "scripts" / "build_works.py"), "--root", str(dest), "--pages-only"]
    return subprocess.run(cmd, capture_output=True, text=True)


def manifest_hits(dest: Path, needle: str, deny_code: str) -> list[str]:
    """A stale media manifest must be caught, and a regenerated one must not list the denied work."""
    hits = []
    check = [sys.executable, str(dest / "scripts" / "check_links.py")]
    r = subprocess.run(check, capture_output=True, text=True)
    if r.returncode == 0 or "who is not granted" not in r.stdout:
        hits.append("check_links.py did not flag the stale media manifest after consent was withdrawn:\n" + r.stdout + r.stderr)
    if HAVE_MEDIA:
        up = [sys.executable, str(dest / "scripts" / "upload_r2_media.py")]
        r = subprocess.run(up + ["--manifest"], capture_output=True, text=True)
        if r.returncode != 0:
            hits.append("upload_r2_media.py --manifest failed after the rebuild:\n" + r.stdout + r.stderr)
        else:
            m = json.loads((dest / "content" / "media-manifest.json").read_text(encoding="utf-8"))
            for o in m["objects"] + m["originals"]:
                if o["student"] == deny_code or needle in o["key"]:
                    hits.append(f"regenerated manifest still lists {o['key']}")
            r = subprocess.run(check, capture_output=True, text=True)
            if r.returncode != 0:
                hits.append("check_links.py fails after regenerating the manifest:\n" + r.stdout + r.stderr)
    return hits


def case_hero() -> str:
    dest = copy_tree()
    tmp = dest.parent
    try:
        home_before = dest / OG_HOME
        wechat_before = dest / OG_WECHAT
        if not home_before.exists() or not wechat_before.exists():
            return "missing og/home.jpg or og/wechat-share-300.jpg in the copied tree"
        baseline = (dest / "site" / "index.html").read_text(encoding="utf-8")
        hero = baseline.split("<!-- gen:hero -->", 1)[1].split("<!-- /gen:hero -->", 1)[0]
        if f'media/ai/orig-{HERO_SLUG}-640.jpg' not in hero or 'work/calico-cat-on-coral/' in hero:
            return "the granted lab hero did not render the redacted original without a portfolio link"
        hash_home_0 = sha256(home_before)
        hash_wechat_0 = sha256(wechat_before)
        deny_student(dest, HERO_CODE)
        r = rebuild(dest)
        if r.returncode != 0:
            sys.stderr.write(r.stdout + r.stderr)
            return "hero rebuild failed"
        log = r.stdout + r.stderr
        if f"hero {HERO_SLUG} is not granted; using {HERO_FALLBACK}" not in log:
            return (
                "hero did not fall back to a granted work; expected "
                f"'hero {HERO_SLUG} is not granted; using {HERO_FALLBACK}' in build output:\n{log}"
            )
        if f"hero={HERO_FALLBACK}" not in r.stdout:
            return f"build did not report hero={HERO_FALLBACK}:\n{log}"
        home_after = dest / OG_HOME
        wechat_after = dest / OG_WECHAT
        if not home_after.exists() or not wechat_after.exists():
            return "og/home.jpg or og/wechat-share-300.jpg missing after rebuild"
        hash_home_1 = sha256(home_after)
        hash_wechat_1 = sha256(wechat_after)
        if hash_home_0 == hash_home_1:
            return f"og/home.jpg hash did not change after withdrawing {HERO_CODE} ({hash_home_0})"
        if hash_wechat_0 == hash_wechat_1:
            return f"og/wechat-share-300.jpg hash did not change after withdrawing {HERO_CODE} ({hash_wechat_0})"
        hits = collect_hits(dest, (HERO_SLUG, "calico-clay", "calico-watercolor"))
        hits += manifest_hits(dest, HERO_SLUG, deny_code=HERO_CODE)
        if (dest / "site" / "student" / HERO_CODE / "index.html").exists():
            hits.append(f"student page still exists: student/{HERO_CODE}/index.html")
        # The fallback work must actually appear as the hero.
        index = (dest / "site" / "index.html").read_text(encoding="utf-8")
        hero = index.split("<!-- gen:hero -->", 1)[1].split("<!-- /gen:hero -->", 1)[0]
        if HERO_FALLBACK not in hero:
            hits.append(f"fallback work {HERO_FALLBACK} not referenced on the home page")
        if HERO_SLUG in index:
            hits.append("denied hero slug still in index.html")
        if hits:
            return "unexpected references to denied hero work:\n" + "\n".join(hits)
        return (
            f"ok: flipped {HERO_CODE} to denied, --pages-only regenerated share cards "
            f"(home {hash_home_0[:12]}→{hash_home_1[:12]}, "
            f"wechat {hash_wechat_0[:12]}→{hash_wechat_1[:12]}), "
            f"hero fell back to {HERO_FALLBACK}, zero references to {HERO_SLUG}"
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def case_lab() -> str:
    dest = copy_tree()
    tmp = dest.parent
    try:
        deny_student(dest, LAB_CODE)
        r = rebuild(dest)
        if r.returncode != 0:
            sys.stderr.write(r.stdout + r.stderr)
            return "lab rebuild failed"
        hits = collect_hits(dest, LAB_FORBIDDEN)
        hits += manifest_hits(dest, "three-cats", deny_code=LAB_CODE)
        # Character / clip pages or files should be gone; calico may remain.
        site = dest / "site"
        if (site / "remix" / "three-cats-gouache" / "index.html").exists():
            hits.append("remix page still exists: remix/three-cats-gouache/index.html")
        index = (site / "index.html").read_text(encoding="utf-8")
        if LAB_ALLOWED not in index and not (site / "assets" / "ai" / "orig-calico-cat-on-coral-640.jpg").exists():
            hits.append(f"granted lab source {LAB_ALLOWED} was incorrectly removed")
        if hits:
            return "unexpected references to denied lab source:\n" + "\n".join(hits)
        return (
            f"ok: flipped {LAB_CODE} to denied, zero references to {LAB_SLUG} "
            f"or its remixes/character/clip; {LAB_ALLOWED} remains"
        )
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> int:
    results = []
    errors = []
    for name, fn in (("hero", case_hero), ("lab", case_lab)):
        msg = fn()
        if msg.startswith("ok:"):
            print(f"[{name}] {msg}")
            results.append(msg)
        else:
            print(f"[{name}] FAIL: {msg}", file=sys.stderr)
            errors.append(msg)
    if errors:
        return 1
    print("ok: consent build covers hero OG cards and one lab source")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
