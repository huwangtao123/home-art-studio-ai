// Run after: python3 scripts/build_works.py --pages-only
import assert from "node:assert/strict";
import { readFileSync, existsSync } from "node:fs";

const read = (path) => readFileSync(new URL("../" + path, import.meta.url), "utf8");
const load = async (src) => (await import("data:text/javascript;base64," + Buffer.from(src).toString("base64"))).default;
const compiled = await load(read("preview-share-worker/worker.js"));
const stock = await load(read("src/worker.js"));
const manifest = JSON.parse(read("preview-share-worker/paths.json"));
const home = Object.keys(manifest).find((x) => x.includes("/home-"));
const wechat = Object.keys(manifest).find((x) => x.includes("/wechat-"));
assert.equal(Object.keys(manifest).length, 2);
assert.ok(manifest[home].owners.length > 1);
assert.equal(manifest[wechat].owners.length, 1);
assert.equal(existsSync(new URL("../site/preview-share", import.meta.url)), false);
assert.equal(existsSync(new URL("../site/preview-share-worker", import.meta.url)), false);
let codes = new Set(manifest[home].owners);
let queries = 0;
const db = { prepare(sql) {
  assert.match(sql, /consent_status = 'granted'/);
  return { bind(...owners) { return { async all() {
    queries++;
    return {success: true, results: owners.filter((code) => codes.has(code)).map((code) => ({code}))};
  } }; } };
} };
let storageHits = 0;
const forbidden = () => { storageHits++; return new Response("not a JPEG", {status: 404}); };
const env = {DB: db, ASSETS: {fetch: forbidden}, MEDIA: {get: forbidden, head: forbidden}};
const host = "https://preview.itsastudio.org";
const call = (key, opts = {}, e = env, url = host, worker = compiled) =>
  worker.fetch(new Request(url + "/" + key, opts), e);
let r = await call(home);
assert.equal(r.status, 200);
assert.equal(r.headers.get("content-type"), "image/jpeg");
assert.match(r.headers.get("cache-control"), /no-store/);
assert.match(r.headers.get("x-robots-tag"), /noindex/);
assert.deepEqual([...new Uint8Array(await r.arrayBuffer()).slice(0, 3)], [255, 216, 255]);
r = await call(wechat, {method: "HEAD"});
assert.equal(r.status, 200);
assert.equal((await r.arrayBuffer()).byteLength, 0);
assert.equal(queries, 2);
const secondaryOwner = manifest[home].owners.find((code) => !manifest[wechat].owners.includes(code));
codes.delete(secondaryOwner);
assert.equal((await call(home, {headers: {"If-None-Match": "*", Range: "bytes=0-2"}})).status, 404);
assert.equal((await call(home, {method: "HEAD"})).status, 404);
assert.equal((await call(wechat)).status, 200);
codes.clear();
assert.equal((await call(wechat)).status, 404);
codes = new Set(manifest[home].owners);
assert.equal((await call(home, {}, {...env, DB: undefined})).status, 404);
assert.equal((await call(home, {}, {...env, DB: {prepare() { throw Error("offline"); }}})).status, 404);
assert.equal((await call(home, {}, {...env, DB: {prepare() {
  return {bind: () => ({all: async () => ({success: false, results: [...codes].map((code) => ({code}))})})};
}}})).status, 404);
assert.equal((await call(home, {method: "POST"})).status, 405);
assert.equal((await call(home, {}, env, "https://itsastudio.org")).status, 404);
assert.equal((await call(home, {}, env, host, stock)).status, 404);
assert.equal((await call(home + ".old")).status, 404);
assert.equal((await call("media/og/home.jpg")).status, 404);
assert.equal((await call("media/og/%68ome.jpg", {}, env, "https://home-art-studio-ai-preview.smartclaw.workers.dev")).status, 404);
assert.equal((await call("media/og/wechat-share-300.jpg", {}, env, "https://unexpected-worker-alias.invalid")).status, 404);
assert.equal(storageHits, 0, "preview cards do not access shared storage or static Assets");
console.log("ok: generated preview JPEGs, per-contributor live consent, privacy headers, stale/legacy URL rejection, host isolation and no storage access");
