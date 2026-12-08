"""Offline first-upgrade tests with no GitHub or Cloudflare writes."""
import copy
import hashlib
import subprocess
import unittest

from preview_deploy import Blocked, json_bytes
from test_preview_deploy import FIXTURE, ASSET_CONFIG
from preview_worker_upgrade import (ALIAS, PREVIEW, PROD, READY, FETCH_START, FETCH_END, LEGACY, Versions, deploy,
                                    rollback_module)

STOCK = b"export default {\n" + FETCH_START + b' return new Response("OLD IMAGE");\n  },\n' + FETCH_END + b' return;\n  }\n};'
HOME, BASE, JPEG = b"new preview", b"old preview", b"fake JPEG"
CANDIDATE = b"new reviewed worker"
HASH = hashlib.sha256(JPEG).hexdigest()
SETTINGS = hashlib.sha256(json_bytes(FIXTURE)).hexdigest()
H, W = "/preview-share/v1/home-card.jpg", "/preview-share/v1/wechat-card.jpg"
PAYLOAD = {}, {}, HOME, STOCK, CANDIDATE, {"home": (H, HASH), "wechat": (W, HASH)}, BASE


class VersionBindingTests(unittest.TestCase):
    def test_d1_aliases_match_but_a_different_database_blocks_activation(self):
        version = "00000000-0000-4000-8000-000000000000"
        instance = Versions.__new__(Versions)
        instance.worker = "/fake"
        actual = copy.deepcopy(FIXTURE["bindings"])
        db = actual[2]
        db["database_id"] = db.pop("id")
        instance.json = lambda method, url: {"id": version, "resources": {"bindings": actual}}
        instance.verify_bindings(version, FIXTURE["bindings"])
        db["database_id"] = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
        with self.assertRaisesRegex(Blocked, "no activation"):
            instance.verify_bindings(version, FIXTURE["bindings"])


class Fake:
    def __init__(self):
        self.v = self.latest_id = "old"
        self.trace = []
        self.alias_bad = False
        self.fail_card = self.stale_legacy = self.external_change = self.drift = self.bad_bindings = False

    def latest(self): return self.latest_id
    def active(self): return "deployment-" + self.v, self.v
    def settings(self): return FIXTURE
    def deployed_script(self): return STOCK
    def asset_token(self, manifest, blobs): return "asset-jwt"
    def stage(self, meta, module):
        assert meta["keep_bindings"] == ["secret_text"]
        assert meta["assets"]["config"]["run_worker_first"] is True
        if module == CANDIDATE:
            if self.drift:
                self.v = "outside"
            self.latest_id = "candidate"
            return "candidate"
        assert READY.encode() in module and b"OLD IMAGE" not in module
        self.latest_id = "safe"
        return "safe"
    def verify_bindings(self, name, expected):
        assert expected == FIXTURE["bindings"]
        if name == "candidate" and self.bad_bindings:
            raise Blocked("staged bindings mismatch")

    def activate(self, name):
        self.trace.append(name)
        assert name in ("safe", "candidate")
        self.v = name

    def probe(self, url, fresh=True):
        headers = {"cache-control": "private, no-store", "x-robots-tag": "noindex, nofollow"}
        if url.startswith(PROD + "/"):
            return 200, {}, b"production"
        if self.v == "old":
            return 200, {}, BASE
        if self.v == "safe":
            if self.stale_legacy and not fresh:
                return 200, {}, b"cached legacy card"
            return (503 if url.endswith("/") else 404), {**headers, "x-studio-preview-mode": READY}, b"safe"
        if url.endswith((H,W)):
            if self.fail_card or (self.alias_bad and url.startswith(ALIAS + "/")):
                if self.external_change:
                    self.v = "outside"
                return 404, {}, b"failure"
            return 200, {**headers, "content-type": "image/jpeg"}, JPEG
        return (200, {}, HOME) if url.endswith("/") else (404, headers, b"no")


class TestUpgrade(unittest.TestCase):
    def test_fallback_worker_serves_no_media_or_asset(self):
        js = '''
const f = m.default;
const env = new Proxy({}, {get(){throw Error("No request can access storage");}});
for (const h of ['https://preview.itsastudio.org','https://home-art-studio-ai-preview.smartclaw.workers.dev']) {
 for (const p of ['/', ...legacy, '/preview-share/v1/test.jpg', '/assets/example.jpg','/api/catalog/works']) {
  const r = await f.fetch(new Request(h+p),env);
  if(r.status!==(p==='/'?503:404) || !r.headers.get('cache-control').includes('no-store')) throw Error(p);
 }
}
'''
        import base64
        code = f'const m=await import("data:text/javascript;base64,{base64.b64encode(rollback_module(STOCK)).decode()}"); const legacy={list(LEGACY)!r};' + js
        subprocess.run(["node", "--input-type=module", "-e", code], check=True)

    def test_success_only_after_fallback(self):
        cf = Fake()
        deploy(cf, PAYLOAD, SETTINGS, ASSET_CONFIG, cf.probe)
        self.assertEqual(cf.trace, ["safe", "candidate"])

    def test_failed_canary_recovers_to_guard_not_old(self):
        cf = Fake()
        cf.fail_card = True
        with self.assertRaises(Blocked):
            deploy(cf, PAYLOAD, SETTINGS, ASSET_CONFIG, cf.probe)
        self.assertEqual(cf.trace, ["safe", "candidate", "safe"])

    def test_cached_old_card_keeps_candidate_inactive(self):
        cf = Fake()
        cf.stale_legacy = True
        with self.assertRaises(Blocked):
            deploy(cf, PAYLOAD, SETTINGS, ASSET_CONFIG, cf.probe)
        self.assertEqual(cf.trace, ["safe"])

    def test_alias_cards_must_also_work(self):
        cf = Fake()
        cf.alias_bad = True
        with self.assertRaises(Blocked):
            deploy(cf, PAYLOAD, SETTINGS, ASSET_CONFIG, cf.probe)
        self.assertEqual(cf.trace, ["safe", "candidate", "safe"])

    def test_reject_unknown_secret_lineage(self):
        cf = Fake()
        cf.latest_id = "different undeployed version with identically named bindings"
        with self.assertRaises(Blocked):
            deploy(cf, PAYLOAD, SETTINGS, ASSET_CONFIG, cf.probe)
        self.assertEqual(cf.trace, [])

    def test_reject_inactive_candidate_with_missing_bindings(self):
        cf = Fake()
        cf.bad_bindings = True
        with self.assertRaises(Blocked):
            deploy(cf, PAYLOAD, SETTINGS, ASSET_CONFIG, cf.probe)
        self.assertEqual(cf.trace, [])

    def test_detect_drift_before_activation(self):
        cf = Fake()
        cf.drift = True
        with self.assertRaises(Blocked):
            deploy(cf, PAYLOAD, SETTINGS, ASSET_CONFIG, cf.probe)
        self.assertEqual(cf.trace, [])

    def test_no_rollback_over_other_deployer(self):
        cf = Fake()
        cf.fail_card = cf.external_change = True
        with self.assertRaises(Blocked):
            deploy(cf, PAYLOAD, SETTINGS, ASSET_CONFIG, cf.probe)
        self.assertEqual(cf.trace, ["safe", "candidate"])


if __name__ == "__main__":
    unittest.main()
