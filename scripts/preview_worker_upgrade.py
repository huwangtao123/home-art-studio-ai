"""One-time, pinned upgrade to consent-gated preview cards; never serves production.

No secrets in prepare/check mode. The reviewed source tree is explicitly pinned;
generated student media and credentials never go in Actions artifacts.
"""
import argparse
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import sys
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener

from preview_deploy import (PREVIEW, KNOWN_MIME, BINARY_PATHS, OBSERVATIONAL_FIELDS, NoRedirect, PageMetadata,
                            Blocked, Cloudflare, asset_routing, git, json_bytes, multipart,
                            canonical_binding, require, require_preview_url, settings_for_upload, unique_json)

BASE = "53d231721b60703c688313181ea7a3fdcf2e07e1"
TREE = "22834772d20c597e1d2c864645a171415af36374"
ALIAS = "https://home-art-studio-ai-preview.smartclaw.workers.dev"
PROD = "https://itsastudio.org"
MARKER = b"const PREVIEW_CARDS = /* generated preview cards */ {};"
CARD = re.compile(r"/preview-share/v1/(home|wechat)-([a-f0-9]{64})\.jpg\Z")
VERSION = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}\Z")
LEGACY = ("/media/og/home.jpg", "/media/og/wechat-share-300.jpg", "/media/og/%68ome.jpg")
READY = "studio-preview-safe-rollback-v1"
FETCH_START = b"  async fetch(request, env) {"
FETCH_END = b"  async scheduled(event, env) {"
SAFE_FETCH = b"""  async fetch(request) {
    const path = new URL(request.url).pathname;
    const page = path === "/" || path === "/index.html";
    return new Response(request.method === "HEAD" ? null : page
      ? "Preview is temporarily unavailable. Please check back shortly. / \xe9\xa2\x84\xe8\xa7\x88\xe6\x9a\x82\xe4\xb8\x8d\xe5\x8f\xaf\xe7\x94\xa8\xe3\x80\x82"
      : "Not found", {
      status: page ? 503 : 404,
      headers: {
        "Content-Type": "text/plain; charset=utf-8",
        "Cache-Control": "private, no-store",
        "X-Robots-Tag": "noindex, nofollow",
        "X-Studio-Preview-Mode": "studio-preview-safe-rollback-v1"
      }
    });
  },
"""


def check_source(root):
    require(git(root, "rev-parse", "HEAD^{tree}").decode().strip() == TREE,
            "The preview branch tree differs from the exact reviewed PR #9 tree")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"),
            "The candidate checkout has unexpected tracked or untracked changes")


def rollback_module(stock):
    require(stock.count(FETCH_START) == stock.count(FETCH_END) == 1,
            "Cannot build image-free fallback from the exact baseline Worker")
    start, end = stock.index(FETCH_START), stock.index(FETCH_END)
    require(start < end, "Unexpected Worker handler order")
    return stock[:start] + SAFE_FETCH + stock[end:]


def collect(root, generated):
    check_source(root)
    stock = git(root, "show", f"{BASE}:src/worker.js")
    source = git(root, "show", "HEAD:src/worker.js")
    require(source.count(MARKER) == 1, "Exact reviewed Worker marker missing")
    pre, post = source.split(MARKER)
    require(0 < len(generated) < 1024 * 1024 and generated.startswith(pre + b"const PREVIEW_CARDS = ")
            and generated.endswith(b";" + post), "Generated module modifies reviewed source beyond image data")
    encoded = generated[len(pre) + len(b"const PREVIEW_CARDS = "):-len(post)-1]
    doc = unique_json(encoded)
    require(isinstance(doc, dict) and len(doc) == 2 and
            json.dumps(doc, separators=(",", ":")).encode() == encoded,
            "Expected exactly two canonical data-only cards")
    approved = json.loads(git(root, "show", "HEAD:content/catalog.json"))
    grants = {s["code"] for s in approved["students"] if s.get("consent_status") == "granted"}
    hashes = {}
    for url, card in doc.items():
        match = CARD.fullmatch(url)
        require(match and isinstance(card, dict) and set(card) == {"owners", "jpeg"},
                "Invalid card path or schema")
        owned, jpeg = card["owners"], card["jpeg"]
        require(isinstance(owned, list) and 1 <= len(owned) <= (3 if match[1] == "home" else 1)
                and all(isinstance(code, str) and code in grants for code in owned)
                and sorted(set(owned)) == owned, "Invalid share-card consent dependencies")
        data = base64.b64decode(jpeg, validate=True)
        require(data[:3] == b"\xff\xd8\xff" and data[-2:] == b"\xff\xd9", "Invalid JPEG")
        digest = sha256(json.dumps(owned).encode("ascii") + b"\0" + data).hexdigest()
        require(digest == match[2], "URL digest does not match the JPEG and consent dependencies")
        require(match[1] not in hashes, "Missing home or WeChat card")
        hashes[match[1]] = (url, sha256(data).hexdigest())
    manifest, blobs, home = {}, {}, None
    for entry in git(root, "ls-tree", "-rz", "HEAD", "site").split(b"\0")[:-1]:
        meta, name_raw = entry.split(b"\t", 1)
        mode, kind, object_id = meta.decode("ascii").split()
        name = name_raw.decode("ascii")
        require(mode == "100644" and kind == "blob" and
                re.fullmatch(r"site/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.[a-z0-9]+", name),
                "Unexpected or unsafe asset path")
        path = name.removeprefix("site")
        require(not path.lower().startswith(("/media/", "/originals/", "/assets/", "/api/", "/preview-share/")),
                "Asset path shadows Worker routes")
        suffix = Path(name).suffix
        require(suffix in KNOWN_MIME and (suffix not in {".png", ".jpg"} or name in BINARY_PATHS),
                "No new binary images in static Assets")
        raw = git(root, "cat-file", "blob", object_id)
        require(len(raw) <= 2 * 1024 * 1024, "Unexpected asset size")
        if suffix == ".html":
            p = PageMetadata()
            p.feed(raw.decode())
            u = PREVIEW + path.removesuffix("index.html")
            require(p.robots == [{"noindex", "nofollow"}] and p.canonical == p.og_url == [u],
                    "Unexpected preview HTML metadata")
            require(len(p.og_image) == 1 and (require_preview_url(p.og_image[0], True)
                    or p.og_image[0] == PREVIEW + hashes["home"][0]), "Unexpected share image")
            require(not any(x.encode() in raw for x in LEGACY), "Legacy share path remains in HTML")
        if path == "/index.html":
            home = raw
            require(all(card[0][1:].encode() in raw for card in hashes.values()), "HTML and module are from different builds")
        encoded_asset = base64.b64encode(raw)
        digest = sha256(encoded_asset + suffix[1:].encode()).hexdigest()[:32]
        data = (encoded_asset, KNOWN_MIME[suffix])
        require(digest not in blobs or blobs[digest] == data, "Asset hash collision")
        manifest[path], blobs[digest] = {"hash": digest, "size": len(raw)}, data
    require(home is not None and 0 < len(manifest) <= 250, "Unexpected preview Asset inventory")
    return manifest, blobs, home, stock, generated, hashes, git(root, "show", f"{BASE}:site/index.html")


class Versions(Cloudflare):
    def latest(self):
        doc = self.json("GET", self.worker + "/versions?page=1&per_page=1")
        items = doc.get("items")
        require(isinstance(items, list) and len(items) == 1 and
                isinstance(items[0], dict) and VERSION.fullmatch(items[0].get("id", "")),
                "Cannot verify latest uploaded Worker version")
        return items[0]["id"]

    def stage(self, metadata, module):
        body, ct = multipart((
            ("metadata", "application/json", json_bytes(metadata), None),
            ("worker.js", "application/javascript+module", module, "worker.js"),
        ))
        result = self.json("POST", self.worker + "/versions", data=body, content_type=ct)
        version = result.get("id", "")
        require(VERSION.fullmatch(version), "No valid inactive version ID received")
        return version

    def verify_bindings(self, v, expected):
        require(VERSION.fullmatch(v), "Invalid staged version ID")
        doc = self.json("GET", self.worker + "/versions/" + v)
        bindings = doc.get("resources", {}).get("bindings")
        require(doc.get("id") == v and isinstance(bindings, list) and
                sorted(json_bytes(canonical_binding(b)) for b in bindings) ==
                sorted(json_bytes(canonical_binding(b)) for b in expected),
                "The inactive version's bindings cannot be verified; no activation")

    def activate(self, v):
        require(VERSION.fullmatch(v), "Invalid version ID")
        self.json("POST", self.worker + "/deployments", data=json_bytes({
            "strategy": "percentage", "versions": [{"version_id": v, "percentage": 100}]
        }), content_type="application/json")
        require(self.active()[1] == v, "Activation could not be confirmed")


def probe(url, *, fresh=True):
    # Never pass a credential and never follow a cross-host response.
    require(url.startswith((PREVIEW + "/", ALIAS + "/", PROD + "/")), "Unexpected HTTP probe host")
    if fresh:
        url += ("&" if "?" in url else "?") + "preview_verify=" + secrets.token_hex(12)
    # A truthful application identifier, not a browser identity. Cloudflare documents
    # this for automated clients on workers.dev: the urllib default gets 403/1010.
    req = Request(url, headers={"Accept-Encoding": "identity", "Cache-Control": "no-cache",
                                "User-Agent": "ItsAStudio-Preview-Release-Check/1.0"})
    try:
        response = build_opener(NoRedirect()).open(req, timeout=30)
    except HTTPError as exc:
        response = exc
    with response:
        data = response.read(2 * 1024 * 1024 + 1)
        require(len(data) <= 2 * 1024 * 1024, "Probe response too large")
        return response.code, {k.lower(): v for k, v in response.headers.items()}, data


# Only the observed Cloudflare Web Analytics module, inserted once immediately
# before </body> on the custom preview host. Nothing else in the page is normalized.
CF_BEACON = re.compile(
    rb"""<script type="module" src="https://static\.cloudflareinsights\.com/beacon\.min\.js/v[a-f0-9]{13,96}" """
    rb"""integrity="sha512-[A-Za-z0-9+/]{86}==" """
    rb"""data-cf-beacon='\{"version":"[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,3}","token":"[a-f0-9]{32}","r":1,"spa":2\}' """
    rb"""crossorigin="anonymous"></script>\n"""
)


def homepage_matches(host, received, expected):
    if received == expected:
        return True
    if host != PREVIEW:
        return False
    prefix, marker, suffix = expected.rpartition(b"</body>")
    if not marker or not received.startswith(prefix) or not received.endswith(marker + suffix):
        return False
    inserted = received[len(prefix):len(received) - len(marker + suffix)]
    return len(inserted) <= 600 and CF_BEACON.fullmatch(inserted) is not None


def verify_preview_baseline(base_home, prober=probe):
    failures = []
    for label, host in (("preview.itsastudio.org", PREVIEW), ("workers.dev alias", ALIAS)):
        try:
            status, headers, body = prober(host + "/")
        except (URLError, TimeoutError):
            failures.append(f"{label}: request could not complete")
            continue
        if status != 200:
            reason = " (Cloudflare 1010)" if status == 403 and body.strip() == b"error code: 1010" else ""
            if headers.get("cf-mitigated") == "challenge":
                reason = " (Cloudflare challenge)"
            failures.append(f"{label}: HTTP {status}{reason}")
        elif not homepage_matches(host, body, base_home):
            failures.append(f"{label}: homepage bytes differ from reviewed baseline")
    require(not failures, "Preview baseline check failed: " + "; ".join(failures))


def verify_legacy(prober, hosts, *, fallback=False):
    for host in hosts:
        for path in LEGACY:
            for fresh in (False, True):
                status, h, _ = prober(host + path, fresh=fresh)
                require(status == 404 and "no-store" in h.get("cache-control", ""),
                        "Legacy preview share URL is still reachable or cacheable")
                if fallback:
                    require(h.get("x-studio-preview-mode") == READY, "Legacy probe did not reach safe fallback")


def verify_fallback(prober):
    for host in (PREVIEW, ALIAS):
        status, h, _ = prober(host + "/")
        require(status == 503 and h.get("x-studio-preview-mode") == READY and
                "no-store" in h.get("cache-control", "") and "noindex" in h.get("x-robots-tag", ""),
                "Fallback is not confirmed on a preview host")
    verify_legacy(prober, (PREVIEW, ALIAS), fallback=True)


def deploy(cf, payload, settings_digest, route, prober=probe):
    manifest, blobs, home, stock, candidate, hashes, base_home = payload
    start = cf.active()
    settings = cf.settings()
    meta = settings_for_upload(settings, settings_digest)
    old_status, _, old_home = prober(PROD + "/")
    verify_preview_baseline(base_home, prober)
    require(old_status == 200 and cf.deployed_script() == stock,
            "Production probe or exact live preview script could not be verified")

    def staged(module, expected_previous):
        require(cf.latest() == expected_previous and cf.active() == start,
                "Latest upload or live version differs before staging; no upload")
        jwt = cf.asset_token(manifest, blobs)
        # keep_bindings uses the latest upload, not necessarily the active version.
        require(cf.latest() == expected_previous and cf.active() == start,
                "Latest upload or live version changed mid-stage; no version uploaded")
        staged_version = cf.stage({**meta, "assets": {"jwt": jwt, "config": route}}, module)
        cf.verify_bindings(staged_version, settings["bindings"])
        return staged_version

    guard = staged(rollback_module(stock), start[1])
    version = staged(candidate, guard)
    require(guard != version and cf.active() == start and cf.latest() == version and
            settings_for_upload(cf.settings(), settings_digest) == meta,
            "Preview changed while staging; no activation attempted")
    # A first activation intentionally places preview in maintenance until its
    # safe fallback is verified. The old artwork-serving deployment is never a rollback target.
    cf.activate(guard)
    verify_fallback(prober)
    settings_for_upload(cf.settings(), settings_digest)
    require(cf.active()[1] == guard, "Preview changed after verifying safe fallback")
    try:
        cf.activate(version)
        settings_for_upload(cf.settings(), settings_digest)
        for host in (PREVIEW, ALIAS):
            current = prober(host + "/")
            require(current[0] == 200 and homepage_matches(host, current[2], home),
                    f"Preview homepage is not the approved build on {host}")
            for path, digest in hashes.values():
                status, h, data = prober(host + path)
                require(status == 200 and h.get("content-type", "").split(";")[0] == "image/jpeg" and
                        "no-store" in h.get("cache-control", "") and
                        "noindex" in h.get("x-robots-tag", "") and sha256(data).hexdigest() == digest,
                        "Live share image did not match the approved build or privacy headers")
        verify_legacy(prober, (PREVIEW, ALIAS))
        live_prod = prober(PROD + "/")
        require(live_prod[0] == 200 and live_prod[2] == old_home, "Production read-only fingerprint changed")
    except Exception:
        # Recover only if we can prove which version is active. Do not overwrite an outside deployment.
        active = cf.active()[1]
        if active == version:
            cf.activate(guard)
        if active in (guard, version):
            verify_fallback(prober)
            print("Candidate not verified; image-free preview fallback is active.", flush=True)
        raise
    print("Verified the updated preview homepage, both share images, legacy routes and unchanged production.", flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("checkout", type=Path)
    p.add_argument("--module", type=Path)
    p.add_argument("--check-source", action="store_true")
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--publish", action="store_true")
    modes.add_argument("--readiness", action="store_true")
    modes.add_argument("--public-check", action="store_true")
    args = p.parse_args()
    try:
        if args.public_check:
            verify_preview_baseline(git(args.checkout, "show", f"{BASE}:site/index.html"))
            print("Both preview hosts match the reviewed baseline (allowing one known Cloudflare analytics tag on the custom hostname); no credentials or writes used.")
            return 0
        if args.check_source:
            check_source(args.checkout)
            return 0
        require(args.module is not None, "Generated module required")
        payload = collect(args.checkout, args.module.read_bytes())
        if not args.publish and not args.readiness:
            print(f"Verified paired source, Worker data and {len(payload[0])} static assets without credentials.")
            return 0
        s = os.environ
        cf = Versions(s.get("CF_ACCOUNT_ID"), s.get("CF_WORKERS_TOKEN"))
        if args.readiness:
            before = cf.active()
            settings = cf.settings()
            fingerprint = sha256(json_bytes({k: v for k, v in settings.items()
                                             if k not in OBSERVATIONAL_FIELDS})).hexdigest()
            settings_for_upload(settings, fingerprint)
            verify_preview_baseline(payload[-1])
            require(cf.latest() == before[1] and cf.deployed_script() == payload[3] and cf.active() == before,
                    "Could not verify exact baseline, active deployment and secret lineage")
            print("Read-only preview checks passed. Nothing was uploaded or activated.")
            print("STUDIO_PREVIEW_SETTINGS_SHA256=" + fingerprint)
            return 0
        deploy(cf, payload, s.get("CF_PREVIEW_SETTINGS_SHA256"),
               asset_routing(s.get("CF_PREVIEW_ASSET_ROUTING")))
        return 0
    except Blocked as exc:
        print(f"Preview upgrade stopped: {exc}", file=sys.stderr)
        return 1
    except Exception:
        print("Preview upgrade stopped on an unexpected response; check Cloudflare without exposing credentials.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
