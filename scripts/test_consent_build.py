#!/usr/bin/env python3
"""Flip one student to denied in a temp copy, rebuild, and expect zero references to that slug."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Use a work that is also the default hero so we also cover hero/WeChat fallback.
SLUG = "purple-cat-on-turquoise"
CODE = "S01"


def collect_hits(site: Path, slug: str) -> list[str]:
    hits = []
    for p in site.rglob("*"):
        if not p.is_file():
            continue
        if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".gif", ".mp4", ".woff", ".woff2", ".ico"}:
            if slug in p.name:
                hits.append(f"file: {p.relative_to(site)}")
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        if slug in text:
            hits.append(f"text: {p.relative_to(site)}")
    return hits


def main() -> int:
    tmp = Path(tempfile.mkdtemp(prefix="consent-build-"))
    try:
        dest = tmp / "site-src"
        ignore = shutil.ignore_patterns(".git", "preview", "__pycache__", "node_modules", ".cache")
        shutil.copytree(ROOT, dest, ignore=ignore, symlinks=True)
        catalog_path = dest / "content" / "catalog.json"
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
        found = False
        for st in catalog["students"]:
            if st["code"] == CODE:
                st["consent_status"] = "denied"
                found = True
        if not found:
            print(f"student {CODE} not in catalog", file=sys.stderr)
            return 1
        catalog_path.write_text(json.dumps(catalog, indent=2) + "\n", encoding="utf-8")
        cmd = [sys.executable, str(dest / "scripts" / "build_works.py"), "--root", str(dest), "--pages-only"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode != 0:
            sys.stderr.write(r.stdout + r.stderr)
            print("rebuild failed", file=sys.stderr)
            return 1
        # The configured hero should have been replaced.
        if SLUG in (r.stdout + r.stderr) and "is not granted; using" not in (r.stdout + r.stderr):
            # still ok as long as files are clean
            pass
        hits = collect_hits(dest / "site", SLUG)
        # Also the student page must be gone
        if (dest / "site" / "student" / CODE / "index.html").exists():
            hits.append(f"student page still exists: student/{CODE}/index.html")
        if hits:
            print("unexpected references to denied work:")
            print("\n".join(hits))
            return 1
        print(f"ok: flipped {CODE} to denied, rebuilt, zero references to {SLUG}")
        return 0
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
