"""Protected static refresh of the existing consent-safe preview Worker.

This does not rerun the first upgrade or execute candidate code in publish mode.
The live module is reused byte-for-byte and only the reviewed static Assets change.
"""
import argparse
import base64
from hashlib import sha256
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import sys
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, build_opener

from preview_deploy import (BINARY_PATHS, Blocked, KNOWN_MIME, NoRedirect, PageMetadata, PREVIEW,
                            asset_routing, git, require, require_preview_url, settings_for_upload, unique_json)
from preview_worker_upgrade import ALIAS, CARD, LEGACY, MARKER, VERSION, Versions, probe, verify_legacy, homepage_matches

FIRST_SAFE = "4a071186b91f9ae67577813175dc2830d6506fe4"
SHA1 = re.compile(r"[0-9a-f]{40}\Z")
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
GAME_HTML = "site/game/index.html"
GAME_RUNTIME = frozenset({GAME_HTML, "site/game/story.css", "site/game/story.js"})
SITE_ALLOWED = frozenset({"site/index.html", "site/style.css"}) | GAME_RUNTIME
GAME_BUILD = frozenset({"scripts/build_works.py", "scripts/templates/story-game.html",
                        "scripts/templates/legacy-game.html", "scripts/test_story_game.mjs"})
DESIGN_DOC = re.compile(r"docs/design-system/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.(?:md|css|html|svg)\Z")
DOCS_ALLOWED = frozenset({"DESIGN.md", "docs/CONTEXT.md", "docs/DESIGN-SYSTEM.md"})
GAME_PROBES = ("/game/", "/game/story.css", "/game/story.js")
GAME_TITLE_FIELDS = {"og:title", "twitter:title"}
GAME_DESCRIPTIONS = {"description", "og:description", "twitter:description"}
APPROVED_GAME_DESCRIPTION = "Make a tiny animated film in three taps. No sign-up or uploads."
APPROVED_MATERIALS_DESCRIPTION = "Open a material packet, make a paper collage, and save it as a PNG. No sign-up or uploads."
APPROVED_GAME_DESCRIPTIONS = frozenset({APPROVED_GAME_DESCRIPTION, APPROVED_MATERIALS_DESCRIPTION})
GAME_ACTIVE_NETWORK = re.compile(r"\b(?:fetch\s*\(|XMLHttpRequest\b|WebSocket\b|EventSource\b|sendBeacon\s*\(|import\s*\()", re.I)
GAME_NETWORK_LITERAL = re.compile(r"""(?:https?:[\s]*//|(?:^|[\s"'`(,=])//[A-Za-z0-9])""", re.I)
HOSTS = (PREVIEW, ALIAS)
REPO = "huwangtao123/home-art-studio-ai"
BRANCH = "feat/r2-d1-mobile-wechat"
STATIC_PROBES = ("/style.css", "/ui/wechat-qr.jpg")


def approved_pr(raw, number, candidate):
    require(isinstance(raw, dict) and raw.get("number") == int(number) and raw.get("state") == "open" and
            raw.get("base", {}).get("ref") == BRANCH and
            (raw.get("base", {}).get("repo") or {}).get("full_name") == REPO and
            (raw.get("head", {}).get("repo") or {}).get("full_name") == REPO and
            raw.get("head", {}).get("sha") == candidate,
            "Expected an open same-repository PR into the fixed preview branch at the reviewed exact SHA")


def verify_pr(number, candidate, token=None):
    require(re.fullmatch(r"[1-9][0-9]{0,8}", number or "") and SHA1.fullmatch(candidate or ""),
            "Specify the positive numeric pull request ID and exact 40-character commit SHA")
    url = f"https://api.github.com/repos/{REPO}/pulls/{number}"
    headers = {"Accept": "application/vnd.github+json",
               "User-Agent": "ItsAStudio-Preview-Release-Check/1.0"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(url, headers=headers)
    try:
        with build_opener(NoRedirect()).open(request, timeout=20) as response:
            body = response.read(1024 * 1024 + 1)
    except HTTPError as exc:
        # Never print response content, request headers, or credentials.
        detail = " (GitHub API rate limit)" if exc.code in (403, 429) and exc.headers.get("X-RateLimit-Remaining") == "0" else ""
        raise Blocked(f"GitHub pull request verification returned HTTP {exc.code}{detail}") from None
    except (URLError, TimeoutError):
        raise Blocked("GitHub pull request verification could not connect") from None
    require(len(body) <= 1024 * 1024, "GitHub PR response exceeded verification limit")
    try:
        doc = unique_json(body)
    except (ValueError, UnicodeError):
        raise Blocked("GitHub pull request verification returned invalid JSON") from None
    approved_pr(doc, number, candidate)


def validate_paths(paths, publishing):
    require(all(path in SITE_ALLOWED | DOCS_ALLOWED | GAME_BUILD or DESIGN_DOC.fullmatch(path)
                for path in paths),
            "Static refresh only allows reviewed homepage, game, and design documentation paths")
    if publishing:
        require(paths & SITE_ALLOWED, "No static changes to publish")


class GameMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.metadata = {}
        self.script_sources = set()
        self.stylesheets = set()
        self.inline_scripts = []
        self.inside_inline_script = False

    def handle_starttag(self, tag, items):
        attrs = dict(items)
        require(tag not in {"base", "iframe", "embed", "object"} and "srcdoc" not in attrs,
                "Game HTML may not include external embedding or a base URL override")
        if tag == "meta" and (attrs.get("name") or attrs.get("property")):
            key = (attrs.get("name") or attrs.get("property")).lower()
            require(key not in self.metadata, "Game HTML has duplicate metadata")
            self.metadata[key] = attrs.get("content")
        if tag == "meta":
            require((attrs.get("http-equiv") or "").lower() != "refresh", "Game HTML may not redirect")
        for key, value in items:
            if key in {"src", "href", "srcset", "action", "poster", "formaction", "ping", "xlink:href"} and value:
                for part in (re.split(r"[\s,]+", value) if key == "srcset" else [value]):
                    if part and key == "srcset" and re.fullmatch(r"\d+(?:\.\d+)?[wx]", part):
                        continue
                    if not part:
                        continue
                    if tag == "link" and key == "href" and "canonical" in (attrs.get("rel") or "").lower().split():
                        require(part == PREVIEW + "/game/", "Game canonical URL is not the fixed preview URL")
                    else:
                        ref = urlsplit(part)
                        require(not ref.scheme and not ref.netloc and not part.lstrip().startswith("//") and
                                not any(char in part for char in "\\%"),
                                "Game external, encoded or non-local resource reference")
                        target = urlsplit(urljoin(PREVIEW + "/game/", part)).path.lower()
                        require(not target.startswith(("/originals/", "/content/", "/api/")) and "-source." not in target,
                                "Game may not link privacy-sensitive or API resources")
                        if tag == "script" and key == "src":
                            self.script_sources.add(target)
                        if tag == "link" and key == "href" and "stylesheet" in (attrs.get("rel") or "").lower().split():
                            self.stylesheets.add(target)
        if attrs.get("style"):
            no_game_network(attrs["style"])
        if tag == "script":
            self.inside_inline_script = not attrs.get("src")
        elif tag == "style":
            self.inside_inline_script = True

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.inside_inline_script = False

    def handle_data(self, data):
        if self.inside_inline_script:
            self.inline_scripts.append(data)


def no_game_network(source):
    source = source.replace("http://www.w3.org/2000/svg", "")
    require(not GAME_NETWORK_LITERAL.search(source) and not GAME_ACTIVE_NETWORK.search(source) and
            not re.search(r"(?:@import\b|\bdata:)", source, re.I),
            "Game runtime includes an external resource or direct network primitive")


def validate_game(current, previous, game_files):
    before, after = GameMarkup(), GameMarkup()
    before.feed(previous.decode())
    after.feed(current.decode())
    mutable = GAME_TITLE_FIELDS | GAME_DESCRIPTIONS
    require({k: v for k, v in before.metadata.items() if k not in mutable} ==
            {k: v for k, v in after.metadata.items() if k not in mutable},
            "Game privacy/metadata changed outside the approved title and descriptions")
    require(set(before.metadata) == set(after.metadata), "Game metadata keys changed unexpectedly")
    for f in GAME_DESCRIPTIONS:
        if after.metadata.get(f) != before.metadata.get(f):
            require(after.metadata.get(f) in APPROVED_GAME_DESCRIPTIONS, "Game description is not the approved copy")
    if game_files:
        require(set(game_files) == {"/game/story.css", "/game/story.js"} and
                "/game/story.css" in after.stylesheets and "/game/story.js" in after.script_sources,
                "Game must reference exactly the approved pair of story CSS and JavaScript resources")
        for raw in game_files.values():
            no_game_network(raw.decode())
    for inline in after.inline_scripts:
        no_game_network(inline)


def game_probes(contents):
    require("/game/" in contents, "Game HTML is missing")
    return {p: (contents[p] if p == "/game/" else sha256(contents[p]).hexdigest()) if p in contents else None
            for p in GAME_PROBES}

def collect(root, baseline, candidate):
    require(SHA1.fullmatch(baseline or "") and SHA1.fullmatch(candidate or "") and baseline != candidate,
            "A distinct exact baseline and candidate commit are required")
    require(git(root, "rev-parse", "HEAD").decode().strip() == candidate,
            "Candidate checkout is not the approved commit")
    git(root, "merge-base", "--is-ancestor", FIRST_SAFE, baseline)
    git(root, "merge-base", "--is-ancestor", baseline, candidate)
    require(not git(root, "status", "--porcelain", "--untracked-files=all"),
            "Candidate checkout is dirty")
    for left, right, publishing in ((FIRST_SAFE, baseline, False), (baseline, candidate, True)):
        paths = set(git(root, "diff", "--no-renames", "--name-only", "-z", left, right).decode().split("\0")[:-1])
        validate_paths(paths, publishing)
        if publishing:
            for path in paths & GAME_BUILD:
                record = git(root, "ls-tree", "HEAD", "--", path)
                require(record.startswith(b"100644 blob ") and record.count(b"\n") == 1,
                        "A reviewed build/test input is deleted, executable or not a regular file")
    config = unique_json(git(root, "show", "HEAD:site.config.json"))
    require(config.get("SITE_URL") == PREVIEW and config.get("NOINDEX") is True,
            "Candidate config is not noindex preview")
    module_source = git(root, "show", "HEAD:src/worker.js")
    grants = {s["code"] for s in unique_json(git(root, "show", "HEAD:content/catalog.json"))["students"]
              if s.get("consent_status") == "granted"}
    manifest, blobs, home, probes, game_files = {}, {}, None, {}, {}
    baseline_paths = set(git(root, "ls-tree", "-rz", "--name-only", baseline, "site/game").decode().split("\0")[:-1])
    pages = []
    for entry in git(root, "ls-tree", "-rz", "HEAD", "site").split(b"\0")[:-1]:
        meta, name = entry.split(b"\t", 1)
        mode, kind, blob = meta.decode("ascii").split()
        name = name.decode("ascii")
        require(mode == "100644" and kind == "blob" and
                re.fullmatch(r"site/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+\.[a-z0-9]+", name),
                "Unexpected non-regular or unsafe asset")
        path = name.removeprefix("site")
        require(not path.lower().startswith(("/api/", "/media/", "/preview-share/", "/originals/", "/assets/")),
                "A static asset shadows a Worker route")
        suffix = Path(path).suffix
        require(suffix in KNOWN_MIME and (suffix not in {".png", ".jpg"} or name in BINARY_PATHS),
                "Unexpected or private binary asset")
        raw = git(root, "cat-file", "blob", blob)
        if path in STATIC_PROBES:
            probes[path] = sha256(raw).hexdigest()
        if name in GAME_RUNTIME:
            game_files["/game/" if name == GAME_HTML else path] = raw
        require(len(raw) <= 2 * 1024 * 1024, "Static asset exceeds size limit")
        if path == "/index.html":
            home = raw
        if suffix == ".html":
            pages.append((path, raw))
        data = base64.b64encode(raw)
        digest = sha256(data + suffix[1:].encode()).hexdigest()[:32]
        rec = (data, KNOWN_MIME[suffix])
        require(digest not in blobs or blobs[digest] == rec, "Cloudflare asset digest collision")
        manifest[path], blobs[digest] = {"hash": digest, "size": len(raw)}, rec
    require(home and 0 < len(manifest) <= 250, "Missing or oversized static Assets manifest")
    old_home = git(root, "show", f"{baseline}:site/index.html")
    pages.append(("/index.html", old_home))
    require(set(probes) == set(STATIC_PROBES), "Required stylesheet or existing QR is absent")
    old_probes = {p: sha256(git(root, "show", f"{baseline}:site{p}")).hexdigest() for p in STATIC_PROBES}
    old_game = {"/game/" if p == GAME_HTML else p.removeprefix("site"): git(root, "show", f"{baseline}:{p}")
                for p in GAME_RUNTIME if p in baseline_paths}
    probes.update(game_probes(game_files))
    old_probes.update(game_probes(old_game))
    validate_game(game_files["/game/"], old_game["/game/"], {p: v for p, v in game_files.items() if p != "/game/"})
    return manifest, blobs, module_source, grants, home, old_home, pages, probes, old_probes


def cards_for(generated, source, grants):
    require(source.count(MARKER) == 1 and 0 < len(generated) < 1024 * 1024,
            "Invalid unchanged Worker or generated module size")
    pre, post = source.split(MARKER)
    prefix = pre + b"const PREVIEW_CARDS = "
    suffix = b";" + post
    require(generated.startswith(prefix) and generated.endswith(suffix),
            "Worker changed outside the existing data-only card marker")
    encoded = generated[len(prefix):-len(suffix)]
    data = unique_json(encoded)
    require(isinstance(data, dict) and len(data) == 2 and
            json.dumps(data, separators=(",", ":")).encode() == encoded,
            "Expected exactly two canonical generated share cards")
    result = {}
    for path, rec in data.items():
        match = CARD.fullmatch(path)
        require(match and isinstance(rec, dict) and set(rec) == {"owners", "jpeg"}, "Invalid card shape")
        kind = match[1]
        owners, jpeg = rec["owners"], base64.b64decode(rec["jpeg"], validate=True)
        require(kind not in result and isinstance(owners, list) and 1 <= len(owners) <= (3 if kind == "home" else 1)
                and all(isinstance(x, str) and x in grants for x in owners) and sorted(set(owners)) == owners,
                "Unknown, ungranted, or invalid card contributors")
        require(jpeg[:3] == b"\xff\xd8\xff" and jpeg[-2:] == b"\xff\xd9", "Invalid JPEG boundaries")
        fingerprint = sha256(json.dumps(owners).encode("ascii") + b"\0" + jpeg).hexdigest()
        require(fingerprint == match[2], "Card URLs do not fingerprint the exact bytes and owners")
        result[kind] = (path, sha256(jpeg).hexdigest())
    return result


def validate_pages(pages, home, old_home, cards):
    urls = {path[1:].encode() for path, _ in cards.values()}
    require(all(all(url in raw for url in urls) for raw in (home, old_home)),
            "The candidate or prior homepage does not link the exact existing consent-gated cards")
    for path, raw in pages:
        page = PageMetadata()
        page.feed(raw.decode())
        url = PREVIEW + path.removesuffix("index.html")
        require(page.robots == [{"noindex", "nofollow"}] and page.canonical == page.og_url == [url],
                "A page has non-preview canonical, OG URL or robots metadata")
        require(len(page.og_image) == 1 and
                ((path in {"/index.html", "/game/index.html"} and page.og_image[0] == PREVIEW + cards["home"][0]) or
                 (path not in {"/index.html", "/game/index.html"} and
                  (page.og_image[0] == PREVIEW + cards["home"][0] or require_preview_url(page.og_image[0], True)))),
                "A page has an unexpected share image")
        require(not any(legacy.encode() in raw for legacy in LEGACY), "Legacy share URL remains in reviewed HTML")


def verify_release(expected_home, cards, probes, prober):
    for host in HOSTS:
        status, _, body = prober(host + "/")
        require(status == 200 and homepage_matches(host, body, expected_home),
                "A preview homepage does not match the expected exact build")
        for path, digest in probes.items():
            status, headers, content = prober(host + path)
            ct = headers.get("content-type", "").split(";")[0]
            if digest is None:
                require(status == 404, "Unexpected story asset outside the reviewed version")
            elif isinstance(digest, bytes):
                require(status == 200 and ct == "text/html" and homepage_matches(host, content, digest),
                        "Preview game HTML does not match exact reviewed bytes")
            else:
                suffix = Path(path).suffix
                types = {KNOWN_MIME[suffix].split(";")[0]}
                if suffix == ".js":
                    types.add("application/javascript")
                require(status == 200 and ct in types and sha256(content).hexdigest() == digest,
                        "Preview stylesheet, game asset or QR did not match reviewed bytes")
        for path, digest in cards.values():
            status, headers, content = prober(host + path)
            require(status == 200 and headers.get("content-type", "").split(";")[0] == "image/jpeg" and
                    "no-store" in headers.get("cache-control", "") and
                    "noindex" in headers.get("x-robots-tag", "") and sha256(content).hexdigest() == digest,
                    "A preview privacy header or share-card digest check failed")
    verify_legacy(prober, HOSTS)


def wait_for_release(cf, expected_version, home, cards, probes, prober, *, nap=sleep):
    # This only retries reads while the precise approved version is active.
    # Never repeat a version upload or activation after an uncertain response.
    for delay in (0, 2, 4, 8):
        if delay:
            nap(delay)
        require(cf.active()[1] == expected_version, "Active preview changed during verification")
        try:
            verify_release(home, cards, probes, prober)
        except (Blocked, OSError):
            if delay == 8:
                raise
        else:
            require(cf.active()[1] == expected_version, "Active preview changed during verification")
            return

def publish(cf, payload, prior_version, candidate_digest, settings_digest, routing, prober=probe, nap=sleep):
    manifest, blobs, source, grants, home, old_home, pages, probes, old_probes = payload
    require(VERSION.fullmatch(prior_version or "") and SHA256.fullmatch(candidate_digest or ""),
            "The independently approved baseline version and tested module digest must be exact")
    start = cf.active()
    require(start[1] == prior_version and cf.latest() == prior_version,
            "Live or latest Worker differs from the approved prior consent-safe version")
    settings = cf.settings()
    meta = settings_for_upload(settings, settings_digest)
    module = cf.deployed_script()
    require(sha256(module).hexdigest() == candidate_digest,
            "The live Worker does not exactly match the regenerated candidate module")
    cards = cards_for(module, source, grants)
    validate_pages(pages, home, old_home, cards)
    verify_release(old_home, cards, old_probes, prober)
    cf.verify_bindings(prior_version, settings["bindings"])
    completion = cf.asset_token(manifest, blobs)
    require(cf.active() == start and cf.latest() == prior_version and
            settings_for_upload(cf.settings(), settings_digest) == meta,
            "Preview deployment, latest upload, or settings changed; no Worker version created")
    pending = cf.stage({**meta, "assets": {"jwt": completion, "config": routing}}, module)
    require(pending != prior_version, "Cloudflare returned the prior version instead of a new version")
    cf.verify_bindings(pending, settings["bindings"])
    require(cf.active() == start and cf.latest() == pending and
            settings_for_upload(cf.settings(), settings_digest) == meta,
            "Preview changed after staging; staged version was not activated")
    try:
        cf.activate(pending)
        require(cf.active()[1] == pending and cf.latest() == pending,
                "The reviewed version cannot be confirmed as active and latest")
        settings_for_upload(cf.settings(), settings_digest)
        wait_for_release(cf, pending, home, cards, probes, prober, nap=nap)
    except Exception as err:
        # An ambiguous activation response is not proof we can touch the active version.
        # Do not overwrite an outside deployment; only revert our own exact version.
        try:
            active = cf.active()[1]
            if active == pending and cf.latest() == pending:
                cf.activate(prior_version)
                wait_for_release(cf, prior_version, old_home, cards, old_probes, prober, nap=nap)
                restored = True
            else:
                restored = False
        except Exception:
            raise Blocked("New version failed and rollback could not be verified; inspect preview manually before retry") from None
        if restored:
            raise Blocked("New version did not verify; the exact prior consent-safe preview was restored") from None
        raise Blocked("New version not verified; no rollback attempted because active/latest is not our version") from err
    return pending


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("check-pr", "check", "prepare", "publish"))
    p.add_argument("checkout", type=Path)
    p.add_argument("--baseline", required=True)
    p.add_argument("--candidate", required=True)
    p.add_argument("--module", type=Path)
    p.add_argument("--pr")
    args = p.parse_args()
    try:
        if args.mode == "check-pr":
            verify_pr(args.pr, args.candidate, os.environ.get("STUDIO_GITHUB_PR_TOKEN"))
            print("Open same-repository PR matches the exact reviewed preview candidate.")
            return 0
        payload = collect(args.checkout, args.baseline, args.candidate)
        if args.mode == "check":
            print(f"Approved static-only diff; {len(payload[0])} static assets.")
        elif args.mode == "prepare":
            require(args.module is not None, "Regenerated Worker module file is required")
            module = args.module.read_bytes()
            cards = cards_for(module, payload[2], payload[3])
            validate_pages(payload[6], payload[4], payload[5], cards)
            # Single digest only; never publish the embedded child-media module as an artifact.
            print(sha256(module).hexdigest())
        else:
            env = os.environ
            cf = Versions(env.get("CF_ACCOUNT_ID"), env.get("CF_WORKERS_TOKEN"))
            version = publish(cf, payload, env.get("CF_PREVIEW_BASE_VERSION"), env.get("CF_PREVIEW_MODULE_SHA256"),
                              env.get("CF_PREVIEW_SETTINGS_SHA256"), asset_routing(env.get("CF_PREVIEW_ASSET_ROUTING")))
            print("Verified same consent-safe Worker and updated static Assets on both preview hosts: " + version)
        return 0
    except Blocked as exc:
        print("Preview refresh stopped: " + str(exc), file=sys.stderr)
        return 1
    except Exception:
        print("Preview refresh stopped on unrecognized data; inspect privately before retrying.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
