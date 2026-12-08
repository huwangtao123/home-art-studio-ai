"""Offline unit tests: no token, no GitHub, and no Cloudflare request."""
import copy
from hashlib import sha256
import json
import unittest

from preview_deploy import (API, PREVIEW, WORKER, Blocked, Cloudflare, assert_preview_page,
                            asset_routing, deploy, json_bytes, settings_for_upload,
                            verify_editorial_changes, unique_json)

ACCOUNT = "0" * 32
AUTH = "fake_cloudflare_token_for_tests"
JWT = "fake_assets_jwt_for_tests_only"
DONE = "fake_assets_completion_token_only"
SCRIPT = b"export default {fetch(){}}"
HOME = f'''<meta name="robots" content="noindex, nofollow">
<link rel="canonical" href="{PREVIEW}/">
<meta property="og:url" content="{PREVIEW}/">
<meta property="og:image" content="{PREVIEW}/media/og/home.jpg">'''.encode()
CARDS = (b"generated home", b"generated wechat")
HASHES = tuple(sha256(x).hexdigest() for x in CARDS)
BUCKET = "home-art-studio-variants"
ASSET = "a" * 32
ASSET_CONFIG = {"run_worker_first": True, "html_handling": "auto-trailing-slash",
                "not_found_handling": "none"}
FIXTURE = {"compatibility_date": "2026-12-01", "compatibility_flags": ["nodejs_compat"],
           "logpush": False, "observability": {"enabled": False}, "bindings": [
               {"name": "ASSETS", "type": "assets"},
               {"name": "MEDIA", "type": "r2_bucket", "bucket_name": BUCKET},
               {"name": "DB", "type": "d1", "id": "01234567-0123-4123-8123-0123456789ab"},
               {"name": "FEEDBACK_SALT", "type": "secret_text"},
               {"name": "FEEDBACK_READ_TOKEN", "type": "secret_text"}]}
PAYLOAD = ({"/index.html": {"hash": ASSET, "size": len(HOME)}},
           {ASSET: (b"ZmFrZQ==", "text/html")}, HOME, SCRIPT, HASHES, HOME)


def digest(value):
    return sha256(json_bytes(value)).hexdigest()


def reply(result):
    return json_bytes({"success": True, "result": result}), "application/json"


class D1SchemaTests(unittest.TestCase):
    def test_old_new_and_consistent_dual_spelling_preserve_database(self):
        db = FIXTURE["bindings"][2]
        target = db["id"]
        for fields in ({"id": target}, {"database_id": target},
                       {"id": target.upper(), "database_id": target}):
            with self.subTest(fields=fields):
                settings = copy.deepcopy(FIXTURE)
                settings["bindings"][2] = {"name": "DB", "type": "d1", **fields}
                metadata = settings_for_upload(settings, digest(settings))
                self.assertIn({"name": "DB", "type": "d1", "database_id": target},
                              metadata["bindings"])

    def test_bad_or_ambiguous_binding_is_rejected_even_with_a_fingerprint(self):
        target = FIXTURE["bindings"][2]["id"]
        for fields in ({}, {"database_id": "-" * 36},
                       {"id": target, "database_id": "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"},
                       {"id": target, "database_id": None}, {"id": target, "unknown": True}):
            with self.subTest(fields=fields):
                settings = copy.deepcopy(FIXTURE)
                settings["bindings"][2] = {"name": "DB", "type": "d1", **fields}
                with self.assertRaisesRegex(Blocked, "DB binding"):
                    settings_for_upload(settings, digest(settings))


class Mock:
    def __init__(self):
        self.calls, self.updates = [], []
        self.settings = copy.deepcopy(FIXTURE)
        self.active_id = "before"
        self.media = CARDS
        self.home = HOME
        self.script = SCRIPT
        self.unknown_asset = self.rollover = self.drift_after = self.gradual = False

    def __call__(self, method, url, auth=None, data=None, content_type=None):
        base = API + "/" + ACCOUNT + "/workers"
        worker = base + "/scripts/" + WORKER
        self.calls.append((method, url, auth))
        if url.startswith(PREVIEW + "/"):
            assert method == "GET" and auth is None
            if url == PREVIEW + "/media/og/home.jpg":
                return self.media[0], "image/jpeg"
            if url == PREVIEW + "/media/og/wechat-share-300.jpg":
                return self.media[1], "image/jpeg"
            if url == PREVIEW + "/":
                return self.home, "text/html; charset=utf-8"
        assert (auth == AUTH and url.startswith(worker)) or (
            auth == JWT and url == base + "/assets/upload?base64=true"), "unexpected API scope"
        if method == "GET" and url == worker + "/settings":
            return reply(self.settings)
        if method == "GET" and url == worker + "/content/v2":
            return self.script, "application/javascript; charset=utf-8"
        if method == "GET" and url == worker + "/deployments":
            versions = [{"percentage": 50 if self.gradual else 100, "version_id": "v1"}]
            return reply({"deployments": [{"id": self.active_id, "versions": versions}]})
        if method == "POST" and url == worker + "/assets-upload-session":
            assert json.loads(data) == {"manifest": PAYLOAD[0]}
            if self.rollover:
                self.active_id = "other"
            return reply({"jwt": JWT, "buckets": [["f" * 32 if self.unknown_asset else ASSET]]})
        if method == "POST" and url == base + "/assets/upload?base64=true":
            assert b'name="' + ASSET.encode() + b'"' in data and b"ZmFrZQ==" in data
            return reply({"jwt": DONE})
        if method == "PUT" and url == worker:
            self.updates.append(data)
            self.active_id = "updated"
            if self.drift_after:
                self.settings["bindings"].pop()
            return reply({"id": WORKER})
        raise AssertionError("Unexpected endpoint")


class EditorialScopeTests(unittest.TestCase):
    def exemplar(self):
        return {
            "content/works.json": {"hero": "art", "works": [{"slug": "art"}]},
            "content/ai-lab.json": {"_note": "Previous", "works": [{"slug": "lab", "orig": "unchanged"}]},
            "content/catalog.json": {
                "students": [{"code": "S01", "consent_status": "granted"},
                             {"code": "S02", "consent_status": "granted"}],
                "works": [{"slug": "art", "student_code": "S01", "class_slug": "unassigned"}],
                "lab_sources": [{"slug": "lab", "student_code": "S02", "note": "Previous"}],
            },
        }

    def test_granted_hero_note_and_story_metadata(self):
        old = self.exemplar()
        new = copy.deepcopy(old)
        new["content/works.json"]["hero"] = "lab"
        new["content/ai-lab.json"]["_note"] = "Now in hero"
        new["content/catalog.json"]["lab_sources"][0]["note"] = "Preview hero"
        new["content/catalog.json"]["works"][0]["story_categories"] = ["character", "story"]
        verify_editorial_changes(old, new)

    def test_hero_cannot_point_at_denied_or_unknown_work(self):
        old = self.exemplar()
        old["content/catalog.json"]["students"][1]["consent_status"] = "denied"
        for slug in ("lab", "missing"):
            with self.subTest(slug=slug), self.assertRaisesRegex(Blocked, "granted consent"):
                new = copy.deepcopy(old)
                new["content/works.json"]["hero"] = slug
                verify_editorial_changes(old, new)

    def test_reject_changes_to_consent_ownership_source_and_schema(self):
        old = self.exemplar()
        for path, metadata in (
            ("students", {"consent_status": "denied"}),
            ("works", {"student_code": "S02"}),
            ("works", {"class_slug": "introduced"}),
            ("works", {"src": "new-private-asset"}),
            ("lab_sources", {"story_categories": ["environment"]}),
            ("works", {"story_categories": ["something-else"]}),
            ("works", {"story_categories": ["story", "story"]}),
        ):
            with self.subTest(path=path, metadata=metadata), self.assertRaises(Blocked):
                new = copy.deepcopy(old)
                new["content/catalog.json"][path][0].update(metadata)
                verify_editorial_changes(old, new)

    def test_reject_duplicate_json_keys(self):
        with self.assertRaisesRegex(Blocked, "Duplicate key"):
            unique_json('{"hero":"art","hero":"lab"}')


class PreviewDeployTests(unittest.TestCase):
    def attempt(self, mock):
        deploy(Cloudflare(ACCOUNT, AUTH, mock), PAYLOAD, digest(FIXTURE), ASSET_CONFIG, HASHES)

    def no_writes(self, mock):
        self.assertFalse([x for x in mock.calls if x[0] != "GET"])

    def test_all_api_paths_and_keep_bindings(self):
        mock = Mock()
        self.attempt(mock)
        self.assertEqual(len(mock.updates), 1)
        body = mock.updates[0]
        self.assertIn(b'"jwt":"' + DONE.encode() + b'"', body)
        self.assertIn(b'"bucket_name":"home-art-studio-variants"', body)
        self.assertIn(b'"database_id":"01234567-0123-4123-8123-0123456789ab"', body)
        self.assertIn(b'"keep_bindings":["secret_text"]', body)
        self.assertIn(b'"compatibility_flags":["nodejs_compat"]', body)
        self.assertNotIn(b'FEEDBACK_', body)
        self.assertFalse(any("/storage/" in u or "/d1/" in u or "/workers/scripts/home-art-studio-ai/" in u
                             for _, u, _ in mock.calls))

    def test_changed_r2_media_blocks_before_any_writes(self):
        mock = Mock()
        mock.media = (b"old hero", CARDS[1])
        with self.assertRaisesRegex(Blocked, "no shared R2 write"):
            self.attempt(mock)
        self.no_writes(mock)

    def test_generated_cards_must_match_manifest_before_a_request(self):
        mock = Mock()
        with self.assertRaisesRegex(Blocked, "unchanged media manifest"):
            deploy(Cloudflare(ACCOUNT, AUTH, mock), PAYLOAD, digest(FIXTURE), ASSET_CONFIG, ("1" * 64, HASHES[1]))
        self.assertEqual(mock.calls, [])

    def test_wrong_public_route_or_baseline_blocks_before_writes(self):
        mock = Mock()
        mock.home = HOME.replace(b"preview.", b"")
        with self.assertRaisesRegex(Blocked, "currently deployed baseline"):
            self.attempt(mock)
        self.no_writes(mock)

    def test_missing_binding_or_runtime_drift_blocks_before_writes(self):
        mock = Mock()
        mock.settings["bindings"].pop()
        with self.assertRaisesRegex(Blocked, "fingerprint drifted"):
            self.attempt(mock)
        self.no_writes(mock)

    def test_unapproved_worker_or_gradual_blocks_before_writes(self):
        for key, value in (("script", b"unreviewed Worker"), ("gradual", True)):
            mock = Mock()
            setattr(mock, key, value)
            with self.assertRaises(Blocked):
                self.attempt(mock)
            self.no_writes(mock)

    def test_unknown_asset_hash_or_external_deploy_never_put(self):
        for attr in ("unknown_asset", "rollover"):
            mock = Mock()
            setattr(mock, attr, True)
            with self.assertRaises(Blocked):
                self.attempt(mock)
            self.assertFalse(mock.updates)

    def test_post_update_drift_is_not_silently_retried(self):
        mock = Mock()
        mock.drift_after = True
        with self.assertRaisesRegex(Blocked, "fingerprint drifted"):
            self.attempt(mock)
        self.assertEqual(len(mock.updates), 1)

    def test_untrusted_binding_even_with_fingerprint_declined(self):
        settings = copy.deepcopy(FIXTURE)
        settings["bindings"][1]["bucket_name"] = "home-art-studio-originals"
        with self.assertRaisesRegex(Blocked, "MEDIA"):
            settings_for_upload(settings, digest(settings))

    def test_prod_canonical_or_missing_noindex_is_declined(self):
        assert_preview_page(HOME, "/index.html")
        for html in (HOME.replace(PREVIEW.encode(), b"https://itsastudio.org"),
                     HOME.replace(b"noindex", b"index"), HOME + HOME):
            with self.assertRaises(Blocked):
                assert_preview_page(html, "/index.html")

    def test_worker_first_routing_required(self):
        self.assertEqual(asset_routing(json.dumps(ASSET_CONFIG)), ASSET_CONFIG)
        with self.assertRaises(Blocked):
            asset_routing(json.dumps({**ASSET_CONFIG, "run_worker_first": False}))


if __name__ == "__main__":
    unittest.main()
