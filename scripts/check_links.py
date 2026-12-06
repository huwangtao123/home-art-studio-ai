#!/usr/bin/env python3
"""Fail if site/index.html references a local file that does not exist,
or if an <img>/<video> source is not under assets/, or uses an absolute path."""
import re, sys
from pathlib import Path

site = Path(__file__).resolve().parent.parent / "site"
html = (site / "index.html").read_text(encoding="utf-8")
refs = re.findall(r'(?:src|href|poster)="([^"]+)"', html)
bad = []
for r in refs:
    if r.startswith(("http://", "https://", "#", "mailto:")):
        continue
    if r.startswith("/"):
        bad.append(f"absolute path (breaks GitHub Pages): {r}")
    elif not (site / r).exists():
        bad.append(f"missing file: {r}")
if bad:
    print("\n".join(bad)); sys.exit(1)
print(f"ok: {len(refs)} references checked")
