#!/usr/bin/env python3
"""Manual, static-only Cloudflare preview publisher. Never uses Wrangler."""
import argparse
import base64
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

API = "https://api.cloudflare.com/client/v4/accounts"
PREVIEW = "https://preview.itsastudio.org"
WORKER = "home-art-studio-ai-preview"
VARIANTS = "home-art-studio-variants"
SHA = re.compile(r"[0-9a-f]{64}\Z")
GIT_SHA = re.compile(r"[0-9a-f]{40}\Z")
ACCOUNT = re.compile(r"[0-9a-f]{32}\Z")
KNOWN_MIME = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
              ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml",
              ".png": "image/png", ".jpg": "image/jpeg", ".txt": "text/plain; charset=utf-8"}
BINARY_PATHS = {"site/favicon.png", "site/ui/wechat-qr.jpg"}
BUILD_AND_TEST_ONLY = {"scripts/build_works.py", "scripts/check_links.py",
                       "scripts/test_consent_build.py", "scripts/test_worker_media.mjs",
                       "scripts/test_story_categories.py", "scripts/test_story_filter.mjs"}
EDITORIAL_FILES = ("content/works.json", "content/ai-lab.json", "content/catalog.json")
STORY_ROLES = {"character", "environment", "story"}
CARDS = ("home.jpg", "wechat-share-300.jpg")
SECRET_NAMES = {"FEEDBACK_READ_TOKEN", "FEEDBACK_SALT"}
RUNTIME_FIELDS = {"cache_options", "compatibility_date", "compatibility_flags", "limits", "logpush",
                  "observability", "placement", "tags", "tail_consumers", "usage_model"}
OBSERVATIONAL_FIELDS = {"annotations", "exports_reconciliation"}


class Blocked(Exception):
    pass


def require(ok, message):
    if not ok:
        raise Blocked(message)


def json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def require_preview_url(value, media=False):
    url = urlsplit(value or "")
    return (url.scheme == "https" and url.netloc == "preview.itsastudio.org" and
            url.path.startswith("/media/og/" if media else "/") and not url.query and not url.fragment)


class PageMetadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.robots, self.canonical, self.og_url, self.og_image = [], [], [], []

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        if tag == "link" and "canonical" in (attrs.get("rel") or "").lower().split():
            self.canonical.append(attrs.get("href"))
        if tag == "meta":
            if attrs.get("name", "").lower() == "robots":
                self.robots.append({item.strip().lower() for item in (attrs.get("content") or "").split(",")})
            if attrs.get("property") == "og:url":
                self.og_url.append(attrs.get("content"))
            if attrs.get("property") == "og:image":
                self.og_image.append(attrs.get("content"))


def assert_preview_page(raw, path):
    page = PageMetadata()
    page.feed(raw.decode("utf-8"))
    expected_url = PREVIEW + path.removesuffix("index.html")
    require(page.robots == [{"noindex", "nofollow"}], "A page is missing exact robots noindex,nofollow")
    require(page.canonical == [expected_url], "A page canonical is not its corresponding preview URL")
    require(page.og_url == [expected_url], "A page og:url is not its corresponding preview URL")
    require(len(page.og_image) == 1 and require_preview_url(page.og_image[0], True),
            "A page share image is not a preview R2 route")


def git(root, *args):
    proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=False)
    require(proc.returncode == 0, "Unable to verify the candidate Git tree")
    return proc.stdout


def unique_json(raw):
    def pairs(items):
        values = {}
        for key, value in items:
            require(key not in values, "Duplicate key in preview editorial JSON")
            values[key] = value
        return values
    return json.loads(raw, object_pairs_hook=pairs)


def verify_editorial_changes(before, after):
    import copy
    expected = copy.deepcopy(before)
    works_file, lab_file, catalog_file = EDITORIAL_FILES
    catalog = after[catalog_file]
    students = {row["code"]: row["consent_status"] for row in catalog["students"]}
    owners = {row["slug"]: row["student_code"] for row in catalog["works"] + catalog.get("lab_sources", [])}

    # Changing which existing, granted piece appears first does not change consent.
    hero = after[works_file]["hero"]
    if hero != before[works_file]["hero"]:
        require(isinstance(hero, str) and students.get(owners.get(hero)) == "granted",
                "Preview hero is not an existing work with granted consent")
        expected[works_file]["hero"] = hero

    for key in ("_note",):
        if key in before[lab_file] and key in after[lab_file]:
            require(isinstance(after[lab_file][key], str), "Unexpected lab note format")
            expected[lab_file][key] = after[lab_file][key]

    for section in ("works", "lab_sources"):
        previous = expected[catalog_file].get(section, [])
        current = catalog.get(section, [])
        require(isinstance(current, list) and len(previous) == len(current),
                "Editorial preview cannot add or remove catalog rows")
        for old, new in zip(previous, current, strict=True):
            require(old["slug"] == new["slug"], "Editorial preview cannot reorder or replace catalog rows")
            if "note" in old and "note" in new:
                require(isinstance(new["note"], str), "Unexpected catalog note format")
                old["note"] = new["note"]
            if section == "works" and old.get("story_categories") != new.get("story_categories"):
                if "story_categories" in new:
                    tags = new["story_categories"]
                    require(isinstance(tags, list) and
                            all(isinstance(tag, str) and tag in STORY_ROLES for tag in tags) and
                            len(set(tags)) == len(tags), "Unexpected story category in editorial preview")
                    old["story_categories"] = tags
                else:
                    old.pop("story_categories", None)

    require(json_bytes(expected) == json_bytes(after),
            "Editorial preview cannot change consent, ownership, catalog structure, or source assets")


def collect_assets(root, base):
    require(GIT_SHA.fullmatch(base or ""), "Approved baseline SHA is unset or invalid")
    git(root, "merge-base", "--is-ancestor", base, "HEAD")
    require(not git(root, "status", "--porcelain", "--untracked-files=all"), "Candidate checkout is dirty")
    changes = git(root, "diff", "--no-renames", "--name-only", "-z", base, "HEAD").decode().split("\0")[:-1]
    require(all((path.startswith("site/") and path not in BINARY_PATHS) or
                (path.startswith("docs/") and path.endswith(".md")) or path in BUILD_AND_TEST_ONLY or path in EDITORIAL_FILES
                for path in changes),
            "This workflow deploys static changes only; code, catalog, media, and binary UI changes need separate review")
    if any(path in EDITORIAL_FILES for path in changes):
        old = {path: unique_json(git(root, "show", base + ":" + path)) for path in EDITORIAL_FILES}
        new = {path: unique_json(git(root, "show", "HEAD:" + path)) for path in EDITORIAL_FILES}
        verify_editorial_changes(old, new)
    config = json.loads(git(root, "show", "HEAD:site.config.json"))
    require(config.get("SITE_URL") == PREVIEW and config.get("NOINDEX") is True,
            "Candidate config is not noindex preview")
    manifest, blobs, home = {}, {}, None
    for entry in git(root, "ls-tree", "-rz", "HEAD", "site").split(b"\0")[:-1]:
        meta, raw_name = entry.split(b"\t", 1)
        mode, kind, object_id = meta.decode("ascii").split()
        name = raw_name.decode("ascii")
        require(mode == "100644" and kind == "blob", "Refusing non-regular static asset")
        require(re.fullmatch(r"site/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.[a-z0-9]+", name),
                "Refusing unexpected static asset path")
        suffix = Path(name).suffix
        require(suffix in KNOWN_MIME and (suffix not in {".jpg", ".png"} or name in BINARY_PATHS),
                "Static upload does not include student media or new binary files")
        path = name.removeprefix("site")
        require(not path.lower().startswith(("/media/", "/assets/", "/originals/", "/api/")),
                "Static assets cannot shadow bound media or API")
        require("-source." not in path and "_index." not in path, "Refusing reserved source or manifest path")
        raw = git(root, "cat-file", "blob", object_id)
        require(len(raw) <= 2 * 1024 * 1024, "Unexpected static asset size")
        if suffix == ".html":
            assert_preview_page(raw, path)
        if path == "/index.html":
            home = raw
        encoded = base64.b64encode(raw)
        digest = sha256(encoded + suffix[1:].encode()).hexdigest()[:32]  # Cloudflare direct uploads documented example.
        data = (encoded, KNOWN_MIME[suffix])
        require(digest not in blobs or blobs[digest] == data, "Unexpected manifest hash collision")
        manifest[path] = {"hash": digest, "size": len(raw)}
        blobs[digest] = data
    require(home is not None and len(manifest) <= 250, "Unexpected site asset inventory")
    worker = git(root, "show", "HEAD:src/worker.js")
    media = json.loads(git(root, "show", "HEAD:content/media-manifest.json"))
    cards = [record for record in media["objects"] if record.get("key") in {f"og/{p}" for p in CARDS}]
    by_key = {record["key"]: record.get("sha256") for record in cards}
    require(len(cards) == len(by_key) == len(CARDS) and all(SHA.fullmatch(x or "") for x in by_key.values()),
            "Unchanged media manifest must pin both existing share-card hashes")
    baseline_home = git(root, "show", f"{base}:site/index.html")
    assert_preview_page(baseline_home, "/index.html")
    return manifest, blobs, home, worker, tuple(by_key[f"og/{path}"] for path in CARDS), baseline_home


def canonical_binding(binding):
    require(isinstance(binding, dict), "Invalid Worker binding")
    if binding.get("type") != "d1":
        return binding
    base = {"name", "type"}
    keys = set(binding) - base
    require(base <= set(binding) and keys in ({"id"}, {"database_id"}, {"id", "database_id"}),
            "DB binding not as expected")
    ids = [binding[k] for k in keys]
    require(all(isinstance(v, str) and re.fullmatch(
        r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}", v) for v in ids)
        and len(set(v.lower() for v in ids)) == 1, "DB binding not as expected")
    return {"name": binding["name"], "type": "d1", "database_id": ids[0].lower()}


def settings_for_upload(settings, expected_digest):
    require(SHA.fullmatch(expected_digest or ""), "Preview settings fingerprint has not been approved")
    require(isinstance(settings, dict) and set(settings) <= RUNTIME_FIELDS | OBSERVATIONAL_FIELDS | {"bindings"},
            "Unexpected Worker settings; need manual review")
    semantic = {k: v for k, v in settings.items() if k not in OBSERVATIONAL_FIELDS}
    require(sha256(json_bytes(semantic)).hexdigest() == expected_digest,
            "Preview runtime/settings fingerprint drifted")
    date = semantic.get("compatibility_date", "")
    require(isinstance(date, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}(?:T00:00:00(?:\.0+)?Z)?", date),
            "Unavailable or unsupported compatibility date")
    bindings = semantic.get("bindings")
    require(isinstance(bindings, list) and all(isinstance(b, dict) for b in bindings),
            "Unavailable settings binding inventory")
    by_name = {b.get("name"): b for b in bindings}
    require(len(by_name) == len(bindings) and set(by_name) == {"ASSETS", "DB", "MEDIA"} | SECRET_NAMES,
            "Unexpected, missing, or duplicate preview bindings")
    require(by_name["ASSETS"] == {"name": "ASSETS", "type": "assets"}, "ASSETS binding not as expected")
    require(by_name["DB"].get("type") == "d1", "DB binding not as expected")
    db = canonical_binding(by_name["DB"])
    media = by_name["MEDIA"]
    require(set(media) == {"name", "type", "bucket_name"} and media["type"] == "r2_bucket" and
            media["bucket_name"] == VARIANTS, "MEDIA is not the existing preview variants binding")
    require(all(by_name[n] == {"name": n, "type": "secret_text"} for n in SECRET_NAMES),
            "Secret binding inventory is not safely preservable")
    return {
        **{k: semantic[k] for k in RUNTIME_FIELDS if k in semantic},
        "bindings": [by_name["ASSETS"], db, media],
        "keep_bindings": ["secret_text"],
        "main_module": "worker.js",
        "compatibility_date": date[:10],
    }


def asset_routing(raw):
    config = json.loads(raw or "{}")
    require(isinstance(config, dict) and set(config) == {"html_handling", "not_found_handling", "run_worker_first"}
            and config["html_handling"] == "auto-trailing-slash"
            and config["not_found_handling"] == "none"
            and config["run_worker_first"] is True,
            "Preview asset routing not independently confirmed, or unknown config")
    return config


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(method, url, auth=None, data=None, content_type=None):
    headers = {"Accept-Encoding": "identity", "Cache-Control": "no-cache"}
    if auth:
        headers["Authorization"] = "Bearer " + auth
    if content_type:
        headers["Content-Type"] = content_type
    try:
        with build_opener(NoRedirect()).open(Request(url, method=method, headers=headers, data=data),
                                            timeout=30) as reply:
            raw = reply.read(8 * 1024 * 1024 + 1)
            require(len(raw) <= 8 * 1024 * 1024, "Response exceeds safe limit")
            return raw, reply.headers.get("Content-Type", "")
    except HTTPError as err:
        raise Blocked(f"{method} {urlsplit(url).path.rsplit('/', 1)[-1]} failed (HTTP {err.code}); no retry") from None
    except OSError:
        raise Blocked("Network error, no automatic retry; if upload was attempted, inspect preview before retry") from None


def multipart(fields):
    boundary = "studio-preview-" + uuid4().hex
    chunks = []
    for name, kind, data, filename in fields:
        content = f'Content-Disposition: form-data; name="{name}"'
        if filename:
            content += f'; filename="{filename}"'
        chunks.append(f"--{boundary}\r\n{content}\r\nContent-Type: {kind}\r\n\r\n".encode() + data + b"\r\n")
    chunks.append(f"--{boundary}--\r\n".encode())
    return b"".join(chunks), f"multipart/form-data; boundary={boundary}"


def is_token(value):
    return isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9._-]{20,4096}", value)


class Cloudflare:
    def __init__(self, account, token, http=fetch):
        require(ACCOUNT.fullmatch(account or ""), "Preview Cloudflare account not configured")
        require(is_token(token), "Preview Cloudflare Workers token not configured")
        self.base = API + "/" + account + "/workers"
        self.worker = self.base + "/scripts/" + WORKER
        self.token, self.http = token, http

    def json(self, method, url, *, data=None, content_type=None, jwt=None):
        raw, _ = self.http(method, url, jwt or self.token, data, content_type)
        result = json.loads(raw)
        require(isinstance(result, dict) and result.get("success") is True and "result" in result,
                "Cloudflare did not confirm successful operation")
        return result["result"]

    def settings(self):
        return self.json("GET", self.worker + "/settings")

    def active(self):
        result = self.json("GET", self.worker + "/deployments")
        deployments = result.get("deployments", []) if isinstance(result, dict) else []
        require(deployments and isinstance(deployments[0], dict), "Cannot verify current preview deployment")
        latest = deployments[0]
        versions = latest.get("versions")
        require(isinstance(versions, list) and len(versions) == 1 and versions[0].get("percentage") == 100
                and isinstance(versions[0].get("version_id"), str) and isinstance(latest.get("id"), str),
                "Preview has an unknown or gradual deployment, or IDs are incomplete")
        return latest["id"], versions[0]["version_id"]

    def deployed_script(self):
        raw, content_type = self.http("GET", self.worker + "/content/v2", self.token)
        if content_type.split(";")[0] in {"application/javascript", "text/javascript", "application/javascript+module"}:
            return raw
        message = BytesParser(policy=policy.default).parsebytes(f"Content-Type: {content_type}\r\n\r\n".encode() + raw)
        require(message.is_multipart(), "Cannot verify preview script upload format")
        parts = list(message.iter_parts())
        require(len(parts) == 1 and parts[0].get_content_type() in {
            "application/javascript", "text/javascript", "application/javascript+module"},
                "Expected exactly one JavaScript module already deployed on preview")
        return parts[0].get_payload(decode=True)

    def asset_token(self, manifest, blobs):
        session = self.json("POST", self.worker + "/assets-upload-session",
                            data=json_bytes({"manifest": manifest}), content_type="application/json")
        jwt, buckets = session.get("jwt"), session.get("buckets")
        require(is_token(jwt) and isinstance(buckets, list) and all(isinstance(b, list) and b for b in buckets),
                "Unexpected Worker assets session response")
        keys = [item for bucket in buckets for item in bucket]
        require(all(isinstance(k, str) and k in blobs for k in keys) and len(keys) == len(set(keys)),
                "Asset service requested an unknown or duplicate hash")
        if not buckets:
            return jwt
        completion = None
        for i, bucket in enumerate(buckets):
            body, ct = multipart((k, blobs[k][1], blobs[k][0], k) for k in bucket)
            result = self.json("POST", self.base + "/assets/upload?base64=true", data=body, content_type=ct, jwt=jwt)
            require(isinstance(result, dict), "Unrecognized assets upload response")
            value = result.get("jwt")
            require(not value or i == len(buckets) - 1, "Unexpected early asset completion token")
            if value:
                completion = value
        require(is_token(completion), "Worker assets upload did not provide completion token")
        return completion

    def update(self, metadata, module):
        body, ct = multipart((
            ("metadata", "application/json", json_bytes(metadata), None),
            ("worker.js", "application/javascript+module", module, "worker.js"),
        ))
        return self.json("PUT", self.worker, data=body, content_type=ct)


def verify_media(http, hashes):
    for path, digest in zip(CARDS, hashes, strict=True):
        require(SHA.fullmatch(digest or ""), "No verified local share-card digest")
        content, content_type = http("GET", PREVIEW + "/media/og/" + path)
        require(content_type.split(";")[0] == "image/jpeg" and sha256(content).hexdigest() == digest,
                f"Preview {path} is not identical to the generated card; no shared R2 write permitted")


def deploy(cf, payload, expected, routing, hashes):
    manifest, blobs, home, module, expected_cards, baseline_home = payload
    require(hashes == expected_cards,
            "Generated share cards differ from the unchanged media manifest; no shared R2 write permitted")
    before = cf.active()
    metadata = settings_for_upload(cf.settings(), expected)
    require(cf.deployed_script() == module, "Deploying a changed or unverified Worker script is out of scope")
    verify_media(cf.http, hashes)
    current_home, current_type = cf.http("GET", PREVIEW + "/")
    require(current_type.split(";")[0] == "text/html" and current_home == baseline_home,
            "The noindex preview homepage does not match the approved currently deployed baseline")
    completion = cf.asset_token(manifest, blobs)
    # Actions serializes its own runs, not uploads from elsewhere. Recheck before PUT.
    require(cf.active() == before, "Preview deployment changed mid-run; no script update attempted")
    require(settings_for_upload(cf.settings(), expected) == metadata, "Preview settings changed mid-run")
    metadata["assets"] = {"jwt": completion, "config": routing}
    print("Attempting fixed preview Worker upload; a later failure is not proof the upload was rolled back.", flush=True)
    cf.update(metadata, module)
    require(cf.active() != before, "Preview update response received but active deployment did not advance")
    settings_for_upload(cf.settings(), expected)
    require(cf.deployed_script() == module, "Post-upload Worker module could not be verified")
    verify_media(cf.http, hashes)
    live, content_type = cf.http("GET", PREVIEW + "/")
    require(content_type.split(";")[0] == "text/html" and live == home,
            "Preview home does not match candidate bytes (check asset routing or zone transforms)")
    assert_preview_page(live, "/index.html")
    print("Verified updated Worker settings and exact noindex preview homepage: " + PREVIEW)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("checkout", type=Path)
    parser.add_argument("--base-sha", required=True)
    parser.add_argument("--check-only", action="store_true")
    args = parser.parse_args()
    try:
        payload = collect_assets(args.checkout, args.base_sha)
        if args.check_only:
            print(f"Validated {len(payload[0])} static assets without credentials or writes.")
            return 0
        env = os.environ
        routing = asset_routing(env.get("CF_PREVIEW_ASSET_ROUTING"))
        cf = Cloudflare(env.get("CF_ACCOUNT_ID"), env.get("CF_WORKERS_TOKEN"))
        deploy(cf, payload, env.get("CF_PREVIEW_SETTINGS_SHA256"), routing,
               (env.get("CF_PREVIEW_HOME_SHA256"), env.get("CF_PREVIEW_WECHAT_SHA256")))
        return 0
    except Blocked as err:
        print(f"Preview blocked: {err}", file=sys.stderr)
        return 1
    except (ValueError, KeyError, TypeError, OSError):
        # Avoid dumping API bodies or malformed secret values into Actions logs.
        print("Preview blocked: invalid or unexpected data; inspect configuration without printing secrets.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
