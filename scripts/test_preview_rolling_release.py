"""No live HTTP, no Cloudflare secrets, no deploys in these mocks."""
import base64
import copy
from hashlib import sha256
import json
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError
import unittest

from preview_deploy import Blocked, PREVIEW, json_bytes
from preview_rolling_release import (APPROVED_GAME_DESCRIPTION, APPROVED_MATERIALS_DESCRIPTION, BRANCH, MARKER, REPO,
                                     approved_pr, cards_for, game_probes, publish, validate_game,
                                     validate_paths, verify_pr, verify_release)
from test_preview_deploy import FIXTURE

OLD = "268246ce-1111-4111-8111-111111111111"
NEW = "33333333-1111-4111-8111-111111111111"
OTHER = "44444444-1111-4111-8111-111111111111"
SRC = b"\n" + MARKER + b"\n"
JPEG = b"\xff\xd8\xffsynthetic-test-only\xff\xd9"
GRANTS = {"S01", "S11"}
CARDS = {}
for kind, owners in (("home", ["S01", "S11"]), ("wechat", ["S11"])):
    rev = sha256(json.dumps(owners).encode("ascii") + b"\0" + JPEG).hexdigest()
    CARDS[f"/preview-share/v1/{kind}-{rev}.jpg"] = {
        "owners": owners, "jpeg": base64.b64encode(JPEG).decode(),
    }
MODULE = SRC.replace(MARKER, b"const PREVIEW_CARDS = " + json.dumps(CARDS, separators=(",", ":")).encode() + b";")
HOME_PATH, WECHAT_PATH = CARDS
HTML = f'''
<meta name="robots" content="noindex, nofollow"><link rel="canonical" href="{PREVIEW}/">
<meta property="og:url" content="{PREVIEW}/"><meta property="og:image" content="{PREVIEW + HOME_PATH}">
<img src="{WECHAT_PATH[1:]}">'''.encode()
BASENAME = (("/index.html", HTML + b"new"),)
SETTINGS = sha256(json_bytes({k: v for k, v in FIXTURE.items() if k not in {"annotations", "exports_reconciliation"}})).hexdigest()
CONFIG = {"run_worker_first": True, "html_handling": "auto-trailing-slash", "not_found_handling": "none"}
CSS, QR = b"html { color: black; }", b"fake jpeg fixture"
PROBES = {"/style.css": sha256(CSS).hexdigest(), "/ui/wechat-qr.jpg": sha256(QR).hexdigest()}
PAYLOAD = ({"/index.html": {"hash": "a" * 32, "size": len(HTML)}}, {"a" * 32: (b"fake", "text/html")},
           SRC, GRANTS, HTML + b"new", HTML, BASENAME, PROBES, PROBES)


class Fake:
    def __init__(self):
        self.current = self.uploaded = OLD
        self.modules = MODULE
        self.deployments, self.assets, self.staged = [], [], []
        self.bad_bindings = self.bad_post_probe = self.outside_race = self.moving_prior = False
        self.drop_prior_binding = self.bad_css = False
        self.stale_reads = 0
        self.settings_value = copy.deepcopy(FIXTURE)
        self.hosts = set()

    def active(self):
        return ("deployment-" + self.current, self.current)

    def latest(self):
        return self.uploaded

    def settings(self):
        return copy.deepcopy(self.settings_value)

    def deployed_script(self):
        return self.modules

    def verify_bindings(self, version, bindings):
        if self.bad_bindings and version == NEW or self.drop_prior_binding and version == OLD:
            raise Blocked("Bindings drift")
        assert bindings == self.settings_value["bindings"]

    def asset_token(self, manifest, blobs):
        self.assets.append((manifest, blobs))
        if self.moving_prior:
            self.current = OTHER
        return "example-completion-token-for-tests"

    def stage(self, metadata, module):
        self.staged.append((metadata, module))
        self.uploaded = NEW
        return NEW

    def activate(self, v):
        self.deployments.append(v)
        self.current = v

    def probe(self, url, *, fresh=True):
        assert url.startswith(PREVIEW + "/") or url.startswith("https://home-art-studio-ai-preview.smartclaw.workers.dev/")
        self.hosts.add(url.split("/")[2])
        if url.endswith("/"):
            if self.current == NEW and self.stale_reads:
                self.stale_reads -= 1
                return 200, {}, HTML
            if self.current == NEW and self.bad_post_probe:
                if self.outside_race:
                    self.current = self.uploaded = OTHER
                return 500, {}, b"error"
            return 200, {}, HTML + (b"new" if self.current == NEW else b"")
        if url.endswith("/style.css"):
            return 200, {"content-type": "text/css"}, b"incorrect" if self.bad_css and self.current == NEW else CSS
        if url.endswith("/ui/wechat-qr.jpg"):
            return 200, {"content-type": "image/jpeg"}, QR
        if url.endswith(tuple(CARDS)):
            return 200, {"content-type": "image/jpeg", "cache-control": "private, no-store", "x-robots-tag": "noindex"}, JPEG
        return 404, {"cache-control": "private, no-store"}, b""


class Rolling(unittest.TestCase):
    def run_publish(self, fake):
        return publish(fake, PAYLOAD, OLD, sha256(MODULE).hexdigest(), SETTINGS, CONFIG, fake.probe, nap=lambda _: None)

    def test_only_new_staged_version_is_activated_after_full_assets_and_binding_checks(self):
        fake = Fake()
        self.assertEqual(self.run_publish(fake), NEW)
        self.assertEqual(fake.deployments, [NEW])
        self.assertEqual(fake.assets, [PAYLOAD[:2]])
        self.assertEqual(fake.staged[0][1], MODULE)
        self.assertEqual(fake.staged[0][0]["assets"]["config"], CONFIG)
        self.assertEqual(fake.staged[0][0]["keep_bindings"], ["secret_text"])
        self.assertEqual(len(fake.hosts), 2)

    def test_reuses_only_exact_generated_module_and_approved_old_version(self):
        for key in ("modules", "current", "uploaded"):
            fake = Fake()
            setattr(fake, key, MODULE + b"mismatch" if key == "modules" else OTHER)
            with self.assertRaises(Blocked):
                self.run_publish(fake)
            self.assertEqual(fake.assets, [])
            self.assertEqual(fake.deployments, [])

    def test_preflight_rejects_wrong_consent_owner_or_changed_content(self):
        with self.assertRaises(Blocked):
            cards_for(MODULE, SRC, {"S11"})
        with self.assertRaises(Blocked):
            cards_for(MODULE + b"extra code", SRC, GRANTS)

    def test_staged_binding_drift_never_activates(self):
        fake = Fake()
        fake.bad_bindings = True
        with self.assertRaisesRegex(Blocked, "Bindings drift"):
            self.run_publish(fake)
        self.assertEqual(fake.deployments, [])

    def test_unsupported_binding_before_asset_upload(self):
        fake = Fake()
        fake.drop_prior_binding = True
        with self.assertRaisesRegex(Blocked, "Bindings drift"):
            self.run_publish(fake)
        self.assertEqual(fake.assets, [])

    def test_live_drift_after_assets_does_not_create_any_version(self):
        fake = Fake()
        fake.moving_prior = True
        with self.assertRaisesRegex(Blocked, "no Worker version created"):
            self.run_publish(fake)
        self.assertFalse(fake.staged or fake.deployments)

    def test_failed_smoke_only_rolls_back_to_the_verified_prior_safe_version(self):
        fake = Fake()
        fake.bad_post_probe = True
        with self.assertRaisesRegex(Blocked, "prior consent-safe preview was restored"):
            self.run_publish(fake)
        self.assertEqual(fake.deployments, [NEW, OLD])

    def test_propagation_is_rechecked_read_only_and_does_not_write_again(self):
        fake = Fake()
        fake.stale_reads = 2
        self.assertEqual(self.run_publish(fake), NEW)
        self.assertEqual(fake.deployments, [NEW])

    def test_changed_css_response_cannot_pass_even_when_html_matches(self):
        fake = Fake()
        fake.bad_css = True
        with self.assertRaisesRegex(Blocked, "prior consent-safe preview was restored"):
            self.run_publish(fake)
        self.assertEqual(fake.deployments, [NEW, OLD])

    def test_only_an_open_same_repo_pull_request_into_the_fixed_branch_is_accepted(self):
        sha = "a" * 40
        pr = {"number": 14, "state": "open", "base": {"ref": BRANCH, "repo": {"full_name": REPO}},
              "head": {"sha": sha, "repo": {"full_name": REPO}}}
        approved_pr(pr, "14", sha)
        for key, changes in (("base", {"ref": "main"}), ("head", {"repo": {"full_name": "other/fork"}}),
                             ("head", {"sha": "b" * 40})):
            edited = copy.deepcopy(pr)
            edited[key].update(changes)
            with self.assertRaises(Blocked):
                approved_pr(edited, "14", sha)
        with self.assertRaises(Blocked):
            approved_pr({**pr, "state": "closed"}, "14", sha)

    def test_failed_smoke_does_not_overwrite_a_third_party_deployment(self):
        fake = Fake()
        fake.bad_post_probe = fake.outside_race = True
        with self.assertRaisesRegex(Blocked, "no rollback attempted"):
            self.run_publish(fake)
        self.assertEqual(fake.deployments, [NEW])
        self.assertEqual(fake.current, OTHER)


class TestGitHubPRRead(unittest.TestCase):
    def test_authenticated_read_stays_scoped_to_exact_github_pr(self):
        sha = "a" * 40
        doc = {"number": 14, "state": "open", "base": {"ref": BRANCH, "repo": {"full_name": REPO}},
               "head": {"sha": sha, "repo": {"full_name": REPO}}}
        with patch("preview_rolling_release.build_opener") as make:
            make.return_value.open.return_value = BytesIO(json.dumps(doc).encode())
            verify_pr("14", sha, "fake-job-token")
            request = make.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, f"https://api.github.com/repos/{REPO}/pulls/14")
            self.assertEqual(request.get_header("Authorization"), "Bearer fake-job-token")

    def test_api_limit_is_visible_without_response_body_or_token(self):
        with patch("preview_rolling_release.build_opener") as make:
            make.return_value.open.side_effect = HTTPError("https://api.github.com/", 403, "hidden",
                {"X-RateLimit-Remaining": "0"}, BytesIO(b"do not display this"))
            with self.assertRaisesRegex(Blocked, r"HTTP 403 \(GitHub API rate limit\)$"):
                verify_pr("14", "a" * 40, "fake-job-token")


class GameScope(unittest.TestCase):
    game = f'''<meta name="robots" content="noindex, nofollow">
<link rel="canonical" href="{PREVIEW}/game/">
<meta property="og:url" content="{PREVIEW}/game/">
<meta property="og:image" content="{PREVIEW + HOME_PATH}">
<meta name="twitter:image" content="{PREVIEW + HOME_PATH}">
<meta name="description" content="old desc">
<meta property="og:description" content="old desc">
<meta name="twitter:description" content="old desc">
<meta property="og:title" content="Old title">
<link rel="stylesheet" href="story.css">
<script src="story.js"></script>'''.encode()
    story = {"/game/story.css": b".card{color:black}",
             "/game/story.js": b"document.createElementNS('http://www.w3.org/2000/svg','g');"}

    def test_allowlisted_game_source_and_design_docs_but_not_data_or_images(self):
        validate_paths({"DESIGN.md", "docs/design-system/tokens.css", "site/game/index.html", "site/game/story.js",
                        "scripts/build_works.py", "scripts/templates/story-game.html", "scripts/test_story_game.mjs"}, True)
        for path in ("src/worker.js", "content/catalog.json", "site/game/raw.jpg", "site/game/game.js",
                     "scripts/templates/another.html", ".github/workflows/deploy-preview-rolling.yml", "site/docs/DESIGN.md"):
            with self.subTest(path=path), self.assertRaises(Blocked):
                validate_paths({"site/game/index.html", path}, True)
        with self.assertRaisesRegex(Blocked, "No static changes"):
            validate_paths({"docs/DESIGN-SYSTEM.md"}, True)

    def test_reviewed_game_title_and_description_can_change_but_share_metadata_stays_exact(self):
        newer = self.game.replace(b"old desc", APPROVED_GAME_DESCRIPTION.encode()).replace(b"Old title", b"New title")
        validate_game(newer, self.game, self.story)
        materials = newer.replace(APPROVED_GAME_DESCRIPTION.encode(), APPROVED_MATERIALS_DESCRIPTION.encode())
        validate_game(materials, newer, self.story)
        for bad in (newer.replace(b"noindex", b"index"),
                    newer.replace(b'twitter:image" content="https://', b'twitter:image" content="http://'),
                    newer.replace(APPROVED_GAME_DESCRIPTION.encode(), b"Unreviewed description"),
                    newer.replace(b'href="story.css"', b'href="//outside.invalid/style.css"'),
                    newer.replace(b'<script src="story.js">', b'<a href="story.js">'),
                    newer + b'<style>#game { background: url(https://outside.invalid/image) }</style>',
                    newer + b'<a href="../originals/cat.jpg">private input</a>'):
            with self.subTest(bad=bad[-90:]), self.assertRaises(Blocked):
                validate_game(bad, self.game, self.story)

    def test_game_cannot_make_external_or_direct_network_requests(self):
        for bad in (b'fetch("/api/feedback")', b"const endpoint='https://external.invalid/s';",
                    b"@import url('//evil.invalid/test.css')"):
            with self.subTest(bad=bad), self.assertRaises(Blocked):
                validate_game(self.game, self.game, {**self.story, "/game/story.js": bad})

    def test_verify_game_on_both_hosts_and_missing_assets_on_prior_version(self):
        cards = {name: (path, sha256(JPEG).hexdigest()) for name, path in zip(("home","wechat"), CARDS)}
        visited = set()
        failed = None
        fixture = Fake()
        def probe(url, **kwargs):
            path = url.split("/", 3)[-1]
            if path == "game/":
                visited.add(url)
                return (200, {"content-type": "text/html"}, self.game + (b"stale" if failed == "html" else b""))
            elif path == "game/story.js" and failed == "unexpected":
                return (200, {"content-type": "text/javascript"}, b"unwanted")
            return fixture.probe(url, **kwargs)
        probes = game_probes({"/game/": self.game})
        verify_release(HTML, cards, probes, probe)
        self.assertEqual(len(visited), 2)
        for failed in ("html", "unexpected"):
            with self.subTest(failed=failed), self.assertRaises(Blocked):
                verify_release(HTML, cards, probes, probe)


if __name__ == "__main__":
    unittest.main()
