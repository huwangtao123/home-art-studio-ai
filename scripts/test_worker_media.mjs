// Unit test for the /media/ route in src/worker.js with a mocked R2 bucket and D1.
// Run: node scripts/test_worker_media.mjs
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";

const src = readFileSync(new URL("../src/worker.js", import.meta.url), "utf8");
const worker = await import("data:text/javascript;base64," + Buffer.from(src).toString("base64"));

const bytes = new Uint8Array(100).map((_, i) => i);
const index = { keys: { "works/a-640.jpg": "S01", "works/b-640.jpg": "S02", "og/home.jpg": null, "ai/clip.mp4": "S10" } };
let granted = ["S01", "S02", "S10"];
const store = { "_index.json": new TextEncoder().encode(JSON.stringify(index)), "works/a-640.jpg": bytes, "works/b-640.jpg": bytes, "og/home.jpg": bytes, "ai/clip.mp4": bytes, "orphan.jpg": bytes };
const etag = '"abc"';
const R2 = {
  async head(k) { return store[k] ? { size: store[k].length, httpEtag: etag } : null; },
  async get(k, opts = {}) {
    const b = store[k];
    if (!b) return null;
    const o = { size: b.length, httpEtag: etag, async text() { return new TextDecoder().decode(b); } };
    if (opts.onlyIf && opts.onlyIf.get && opts.onlyIf.get("if-none-match") === etag) return o; // precondition failed: no body
    const r = opts.range && opts.range.get && opts.range.get("range");
    if (r) { const m = /bytes=(\d+)-(\d+)/.exec(r); o.range = { offset: +m[1], length: +m[2] - +m[1] + 1 }; o.body = b.slice(+m[1], +m[2] + 1); }
    else { o.range = { offset: 0, length: b.length }; o.body = b; } // the real R2 reports a range even when none was asked for
    return o;
  },
};
const DB = { prepare: () => ({ async all() { return { results: granted.map((code) => ({ code })) }; } }) };
const env = { MEDIA: R2, DB, ASSETS: { fetch: async () => new Response("asset") } };
const call = (path, init = {}, e = env) => worker.default.fetch(new Request("https://preview.itsastudio.org" + path, init), e);

let r = await call("/media/works/a-640.jpg");
assert.equal(r.status, 200); assert.equal(r.headers.get("content-type"), "image/jpeg");
assert.equal(r.headers.get("etag"), etag); assert.match(r.headers.get("cache-control"), /max-age=3600/);
assert.equal((await r.arrayBuffer()).byteLength, 100); assert.equal(r.headers.get("content-range"), null);
r = await call("/media/works/a-640.jpg", { headers: { "If-None-Match": etag } }); assert.equal(r.status, 304);
r = await call("/media/works/a-640.jpg", { headers: { Range: "bytes=10-19" } });
assert.equal(r.status, 206); assert.equal(r.headers.get("content-range"), "bytes 10-19/100");
r = await call("/media/works/a-640.jpg", { method: "HEAD" }); assert.equal(r.status, 200); assert.equal(r.headers.get("content-length"), "100");
r = await call("/media/og/home.jpg"); assert.equal(r.status, 404); // legacy preview collage is blocked
r = await worker.default.fetch(new Request("https://itsastudio.org/media/og/home.jpg"), env);
assert.equal(r.status, 200, "production legacy route is unchanged");
r = await call("/media/ai/clip.mp4"); assert.equal(r.headers.get("content-type"), "video/mp4");
for (const bad of ["/media/orphan.jpg", "/media/_index.json", "/media/originals/x.jpg", "/media/works/../_index.json", "/media/works/nope.jpg"]) {
  r = await call(bad); assert.equal(r.status, 404, bad);
}
r = await call("/media/works/a-640.jpg", { method: "POST" }); assert.equal(r.status, 405);
r = await call("/media/works/a-640.jpg", {}, { ...env, MEDIA: undefined }); assert.equal(r.status, 404);
r = await call("/assets/works/purple-cat-on-turquoise-source.jpg"); assert.equal(r.status, 404);

// Consent withdrawn in D1: gated keys 404 once the 60 s cache expires; legacy preview collage stays blocked.
granted = ["S02", "S10"];
const realNow = Date.now; Date.now = () => realNow() + 61_000;
r = await call("/media/works/a-640.jpg"); assert.equal(r.status, 404, "denied S01 must not be served");
r = await call("/media/works/b-640.jpg"); assert.equal(r.status, 200);
r = await call("/media/og/home.jpg"); assert.equal(r.status, 404);
// D1 unavailable: gated keys fail closed.
Date.now = () => realNow() + 130_000;
r = await call("/media/works/b-640.jpg", {}, { ...env, DB: { prepare: () => { throw new Error("down"); } } }); assert.equal(r.status, 404);
Date.now = realNow;
console.log("ok: worker /media/ route: 200/304/206/HEAD, unindexed + traversal + originals 404, consent gate and fail-closed");
