#!/usr/bin/env python3
"""Upload public image variants to a private R2 bucket.

R2 is not enabled on this Cloudflare account. Enabling it may require adding
a payment method even for the free allotment. This script exits without
uploading unless R2_ACCOUNT_ID, R2_BUCKET, and API credentials are set, and
never enables the product or changes billing.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "content" / "media-manifest.json"


def main() -> int:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if not data.get("r2_enabled"):
        print(
            "R2 is not enabled (see content/media-manifest.json). "
            "Leaving images in site/assets. Not enabling R2 or adding billing."
        )
        return 2
    bucket = os.environ.get("R2_BUCKET") or data.get("bucket")
    account = os.environ.get("R2_ACCOUNT_ID")
    if not bucket or not account:
        print("Missing R2_BUCKET or R2_ACCOUNT_ID; nothing uploaded.")
        return 2
    print("Credentials present, but this preview branch keeps assets in Git.")
    print("Implement the upload only after a private bucket exists.")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
