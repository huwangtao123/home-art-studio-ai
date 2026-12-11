// Serves the static site from ./site (via the ASSETS binding), plus the anonymous feedback API:
//   POST /api/feedback          store one reaction (+ optional comment) in D1 (binding DB)
//   GET  /api/feedback/status   { enabled: true } only when the DB binding exists
//   GET  /api/feedback/summary  totals + recent comments; needs "Authorization: Bearer <FEEDBACK_READ_TOKEN>"
//   GET  /api/catalog/status|works|students|classes  public catalog (consent-filtered)
// Other /api/* paths return 404 JSON. The D1 binding is shared by the preview and production
// Workers. Without a DB binding, POST/summary answer 503 and status returns { enabled: false },
// so the on-page form stays hidden. The MEDIA (R2) binding is on the preview Worker only for now;
// without it /media/* returns 404.
// Privacy: no names, emails or raw IPs are stored. The client IP is only used as a salted SHA-256
// (salt = secret FEEDBACK_SALT) for a per-visitor rate limit, kept at most 24 hours, then nulled;
// emails and phone numbers typed into a comment are replaced with [removed] before storage.
// A scheduled cron (and the same cleanup on insert) clears stale ip_hash values
// and deletes rows older than 180 days. There is also a global cap of 500 new rows per 24 hours.
// GET|HEAD /media/<key>  photo and video variants from the private R2 bucket bound as MEDIA
//   (home-art-studio-variants). The bucket has no r2.dev URL and no custom domain; this route is the
//   only way to read it. Each key must be listed in the bucket's _index.json with the student code
//   that gates it, and that student must be consent_status = 'granted' in D1 (cached 60 s);
//   anything else is 404. ETag, 304 and Range are handled here.
// Full-resolution masters are in a second private bucket (home-art-studio-originals) that is NOT bound to
// any Worker. Requests for *-source.jpg (or .jpeg/.png/.webp) and for /originals/ return 404.
// Content-Type is also set here by file extension so a mis-typed
// assets upload cannot serve HTML, CSS, JS, or media as octet-stream.
const TYPES = {
  html: "text/html; charset=utf-8",
  css: "text/css; charset=utf-8",
  js: "text/javascript; charset=utf-8",
  mjs: "text/javascript; charset=utf-8",
  json: "application/json; charset=utf-8",
  svg: "image/svg+xml",
  png: "image/png",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  webp: "image/webp",
  gif: "image/gif",
  ico: "image/x-icon",
  mp4: "video/mp4",
  webm: "video/webm",
  wasm: "application/wasm",
  txt: "text/plain; charset=utf-8",
  map: "application/json"
};

function typeFor(pathname) {
  const base = pathname.split("/").pop() || "";
  if (!base || !base.includes(".")) return "text/html; charset=utf-8";
  const ext = base.split(".").pop().toLowerCase();
  return TYPES[ext] || null;
}

const SECTIONS = ["home", "ai-lab", "portfolio", "studio", "game", "remix", "work", "other"];
const REACTIONS = ["love", "like", "unsure"];
const MAX_BODY = 4096, MAX_COMMENT = 500, RATE_MAX = 5, RATE_WINDOW_MIN = 10;
const GLOBAL_CAP_24H = 500, HASH_TTL_HOURS = 24, ROW_TTL_DAYS = 180;

// Allow-list of page values we will store. Keep in sync with content/works.json and content/ai-lab.json.
const ALLOWED_PAGES = new Set([
  "/",
  "/index.html",
  "/game/",
  "/game/index.html",
  "/work/purple-cat-on-turquoise/",
  "/work/portrait-with-glasses/",
  "/work/love-mom-portrait/",
  "/work/mothers-day-portrait/",
  "/work/red-sofa/",
  "/work/mid-autumn-lanterns/",
  "/work/bow-bedroom/",
  "/work/living-room/",
  "/work/night-cafe-study/",
  "/remix/three-cats-gouache/",
  "/remix/three-cats-clay/",
  "/remix/three-cats-riso/",
  "/remix/calico-clay/",
  "/remix/calico-watercolor/",
  "/class/unassigned/",
  "/student/S01/",
  "/student/S02/",
  "/student/S03/",
  "/student/S04/",
  "/student/S05/",
  "/student/S06/",
  "/student/S07/",
  "/student/S08/",
  "/student/S09/",
]);

function normalizePage(page) {
  page = String(page || "/").split("?")[0].split("#")[0];
  if (!page.startsWith("/") || page.length > 200 || /[\s<>"']/.test(page)) return null;
  if (ALLOWED_PAGES.has(page)) return page;
  if (page.length > 1 && page.endsWith("/") && ALLOWED_PAGES.has(page.slice(0, -1))) return page.slice(0, -1);
  if (!page.endsWith("/") && ALLOWED_PAGES.has(page + "/")) return page + "/";
  if (page.endsWith("/index.html")) {
    const slim = page === "/index.html" ? "/" : page.slice(0, -10);
    if (ALLOWED_PAGES.has(slim)) return slim;
  }
  return null;
}

function json(data, status = 200, extra = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff", ...extra },
  });
}

async function sha256hex(text) {
  const buf = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

function scrub(text) {
  return text
    .replace(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g, "")
    .replace(/[^\s@]+@[^\s@]+\.[^\s@]+/g, "[removed]")
    .replace(/(?:\+?\d[\s().-]?){7,}/g, "[removed]")
    .trim();
}

function sameOrigin(request, url) {
  const origin = request.headers.get("origin");
  return !origin || origin === url.origin;
}

async function tokenOk(request, env) {
  const want = env.FEEDBACK_READ_TOKEN || "";
  const got = (request.headers.get("authorization") || "").replace(/^Bearer\s+/i, "");
  const [a, b] = await Promise.all([sha256hex(want), sha256hex(got)]);
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return want.length > 0 && diff === 0;
}

async function cleanup(env) {
  await env.DB.prepare(
    "DELETE FROM feedback WHERE created_at <= strftime('%Y-%m-%dT%H:%M:%fZ', 'now', ?1)"
  ).bind(`-${ROW_TTL_DAYS} days`).run();
  await env.DB.prepare(
    "UPDATE feedback SET ip_hash = NULL WHERE ip_hash IS NOT NULL AND created_at <= strftime('%Y-%m-%dT%H:%M:%fZ', 'now', ?1)"
  ).bind(`-${HASH_TTL_HOURS} hours`).run();
}

async function postFeedback(request, env, url) {
  if (!sameOrigin(request, url)) return json({ error: "bad_origin" }, 403);
  if (!(request.headers.get("content-type") || "").toLowerCase().startsWith("application/json")) return json({ error: "json_only" }, 415);
  const len = Number(request.headers.get("content-length") || 0);
  if (len > MAX_BODY) return json({ error: "too_large" }, 413);
  const raw = await request.text();
  if (raw.length > MAX_BODY) return json({ error: "too_large" }, 413);
  let b;
  try { b = JSON.parse(raw); } catch (e) { return json({ error: "bad_json" }, 400); }
  if (!b || typeof b !== "object" || Array.isArray(b)) return json({ error: "bad_json" }, 400);
  // honeypot: real visitors never see or fill hp_note; pretend success, store nothing
  if (typeof b.hp_note === "string" && b.hp_note.trim() !== "") return json({ ok: true });
  const reaction = String(b.reaction || "");
  const section = String(b.section || "");
  const lang = String(b.lang || "");
  if (!REACTIONS.includes(reaction)) return json({ error: "bad_reaction" }, 400);
  if (!SECTIONS.includes(section)) return json({ error: "bad_section" }, 400);
  if (lang !== "en" && lang !== "zh") return json({ error: "bad_lang" }, 400);
  const page = normalizePage(b.page || "/");
  if (!page) return json({ error: "bad_page" }, 400);
  let comment = b.comment == null ? "" : String(b.comment);
  if (comment.length > MAX_COMMENT) return json({ error: "comment_too_long", max: MAX_COMMENT }, 400);
  comment = scrub(comment);
  await cleanup(env);
  const dayCount = await env.DB.prepare(
    "SELECT COUNT(*) AS n FROM feedback WHERE created_at > strftime('%Y-%m-%dT%H:%M:%fZ', 'now', ?1)"
  ).bind("-1 day").first();
  if (dayCount && dayCount.n >= GLOBAL_CAP_24H) {
    return json({ error: "over_capacity", retry_after_min: 60 }, 429, { "retry-after": "3600" });
  }
  const ip = request.headers.get("cf-connecting-ip") || "unknown";
  const ipHash = (await sha256hex((env.FEEDBACK_SALT || "") + "|" + ip)).slice(0, 32);
  const recent = await env.DB.prepare(
    "SELECT COUNT(*) AS n FROM feedback WHERE ip_hash = ?1 AND created_at > strftime('%Y-%m-%dT%H:%M:%fZ', 'now', ?2)"
  ).bind(ipHash, `-${RATE_WINDOW_MIN} minutes`).first();
  if (recent && recent.n >= RATE_MAX) return json({ error: "rate_limited", retry_after_min: RATE_WINDOW_MIN }, 429, { "retry-after": String(RATE_WINDOW_MIN * 60) });
  const row = await env.DB.prepare(
    "INSERT INTO feedback (page, section, lang, reaction, comment, ip_hash) VALUES (?1, ?2, ?3, ?4, ?5, ?6) RETURNING id"
  ).bind(page, section, lang, reaction, comment || null, ipHash).first();
  return json({ ok: true, id: row ? row.id : null }, 201);
}

async function summary(request, env, url) {
  if (!(await tokenOk(request, env))) return json({ error: "unauthorized" }, 401, { "www-authenticate": "Bearer" });
  const days = Math.max(1, Math.min(365, parseInt(url.searchParams.get("days") || "30", 10) || 30));
  const since = `-${days} days`;
  const q = (sql) => env.DB.prepare(sql).bind(since).all();
  const where = "WHERE created_at > strftime('%Y-%m-%dT%H:%M:%fZ', 'now', ?1)";
  const [total, byReaction, bySection, byLang, recent] = await Promise.all([
    env.DB.prepare(`SELECT COUNT(*) AS n FROM feedback ${where}`).bind(since).first(),
    q(`SELECT reaction, COUNT(*) AS n FROM feedback ${where} GROUP BY reaction`),
    q(`SELECT section, COUNT(*) AS n FROM feedback ${where} GROUP BY section ORDER BY n DESC`),
    q(`SELECT lang, COUNT(*) AS n FROM feedback ${where} GROUP BY lang`),
    q(`SELECT id, created_at, page, section, lang, reaction, comment FROM feedback ${where} AND comment IS NOT NULL ORDER BY id DESC LIMIT 50`),
  ]);
  return json({
    days, total: total ? total.n : 0,
    by_reaction: byReaction.results, by_section: bySection.results, by_lang: byLang.results,
    recent_comments: recent.results,
  });
}


// Catalog lives in the same D1 as feedback (binding DB) on preview for now.
// Optional CATALOG binding can point at a dedicated database later.
function catalogDb(env) {
  return env.CATALOG || env.DB || null;
}

const WORKS_PUBLIC_SQL = `SELECT w.slug, w.title_en, w.title_zh, w.caption_en, w.caption_zh,
  w.alt_en, w.alt_zh, w.is_ai_remix, w.sort_order,
  s.code AS student_code, c.slug AS class_slug, c.name_en AS class_name_en, c.name_zh AS class_name_zh
FROM works w
JOIN students s ON s.id = w.student_id
JOIN classes c ON c.id = w.class_id
WHERE s.consent_status = 'granted'`;

function publicWork(row, origin) {
  const slug = row.slug;
  return {
    ...row,
    page: `${origin}/work/${slug}/`,
    image: `${origin}/media/works/${slug}-640.jpg`,
    image_webp: `${origin}/media/works/${slug}-640.webp`,
  };
}

async function catalogApi(request, env, url) {
  const db = catalogDb(env);
  const p = url.pathname.replace(/\/+$/, "") || "/";
  if (p === "/api/catalog" || p.startsWith("/api/catalog/")) {
    if (request.method !== "GET") return json({ error: "method_not_allowed" }, 405, { allow: "GET" });
  }
  if (p === "/api/catalog/status") {
    return json({ enabled: !!db, media: "assets" });
  }
  if (!db) return json({ error: "catalog_not_configured" }, 503);
  try {
    if (p === "/api/catalog/works" && request.method === "GET") {
      const student = (url.searchParams.get("student") || "").trim();
      const cls = (url.searchParams.get("class") || "").trim();
      let sql = WORKS_PUBLIC_SQL;
      const binds = [];
      if (student) {
        if (!/^S\d{2,}$/.test(student)) return json({ error: "bad_student" }, 400);
        sql += " AND s.code = ?1";
        binds.push(student);
      }
      if (cls) {
        if (!/^[a-z0-9-]{1,40}$/.test(cls)) return json({ error: "bad_class" }, 400);
        sql += student ? " AND c.slug = ?2" : " AND c.slug = ?1";
        binds.push(cls);
      }
      sql += " ORDER BY w.sort_order, w.id";
      const stmt = db.prepare(sql);
      const q = binds.length ? stmt.bind(...binds) : stmt;
      const rows = await q.all();
      const origin = url.origin;
      return json({ works: (rows.results || []).map((row) => publicWork(row, origin)) });
    }
    if (p === "/api/catalog/students" && request.method === "GET") {
      const rows = await db.prepare(
        `SELECT s.code, COUNT(w.id) AS work_count
         FROM students s
         JOIN works w ON w.student_id = s.id
         WHERE s.consent_status = 'granted'
         GROUP BY s.code
         ORDER BY s.code`
      ).all();
      return json({ students: rows.results || [] });
    }
    if (p === "/api/catalog/classes" && request.method === "GET") {
      const rows = await db.prepare(
        `SELECT c.slug, c.name_en, c.name_zh, c.age_band, c.schedule_text, COUNT(w.id) AS work_count
         FROM classes c
         JOIN works w ON w.class_id = c.id
         JOIN students s ON s.id = w.student_id AND s.consent_status = 'granted'
         GROUP BY c.id
         ORDER BY c.slug`
      ).all();
      return json({ classes: rows.results || [] });
    }
  } catch (e) {
    return json({ error: "server_error" }, 500);
  }
  if (p.startsWith("/api/catalog")) return json({ error: "not_found" }, 404);
  return null;
}

async function api(request, env, url) {
  const p = url.pathname.replace(/\/+$/, "") || "/";
  if (p === "/api/feedback/status") {
    if (request.method !== "GET") return json({ error: "method_not_allowed" }, 405, { allow: "GET" });
    return json({ enabled: !!env.DB });
  }
  if (p === "/api/feedback" || p === "/api/feedback/summary") {
    if (!env.DB) return json({ error: "feedback_not_configured" }, 503);
    try {
      if (p === "/api/feedback" && request.method === "POST") return await postFeedback(request, env, url);
      if (p === "/api/feedback/summary" && request.method === "GET") return await summary(request, env, url);
    } catch (e) {
      return json({ error: "server_error" }, 500);
    }
    return json({ error: "method_not_allowed" }, 405, { allow: p === "/api/feedback" ? "POST" : "GET" });
  }
  return json({ error: "not_found" }, 404);
}

// ---- /media/<key>: R2 variants, consent-gated -------------------------------------------------
const MEDIA_KEY = /^[a-z0-9][a-z0-9._\/-]{0,200}$/;
const MEDIA_TTL_MS = 60_000;
let mediaIndexCache = { at: 0, keys: null };
let grantedCache = { at: 0, codes: null };

async function mediaIndex(env) {
  const now = Date.now();
  if (mediaIndexCache.keys && now - mediaIndexCache.at < MEDIA_TTL_MS) return mediaIndexCache.keys;
  try {
    const obj = await env.MEDIA.get("_index.json");
    if (!obj) return mediaIndexCache.keys;
    const doc = JSON.parse(await obj.text());
    mediaIndexCache = { at: now, keys: doc && doc.keys ? doc.keys : {} };
  } catch (_) {
    // keep serving the last good index; with none, every key is 404
  }
  return mediaIndexCache.keys;
}

async function grantedStudents(env) {
  const now = Date.now();
  if (grantedCache.codes && now - grantedCache.at < MEDIA_TTL_MS) return grantedCache.codes;
  const db = catalogDb(env);
  if (!db) return new Set();
  try {
    const rs = await db.prepare("SELECT code FROM students WHERE consent_status = 'granted'").all();
    grantedCache = { at: now, codes: new Set((rs.results || []).map((r) => r.code)) };
    return grantedCache.codes;
  } catch (_) {
    return new Set(); // fail closed, and do not cache the failure
  }
}

function mediaNotFound() {
  return new Response("Not found", { status: 404, headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "no-store" } });
}

// Build-only data; the checked-in Worker serves no preview card bytes.
const PREVIEW_CARDS = /* generated preview cards */ {};
const PREVIEW_SHARE_HOST = "preview.itsastudio.org";
const PREVIEW_SHARE_ALIAS = "home-art-studio-ai-preview.smartclaw.workers.dev";
const LEGACY_PREVIEW_CARDS = new Set(["og/home.jpg", "og/wechat-share-300.jpg"]);

async function previewShareResponse(request, env, url) {
  if (url.hostname !== PREVIEW_SHARE_HOST && url.hostname !== PREVIEW_SHARE_ALIAS) return mediaNotFound();
  if (request.method !== "GET" && request.method !== "HEAD") {
    return new Response(null, { status: 405, headers: { allow: "GET, HEAD", "cache-control": "no-store" } });
  }
  if (!Object.hasOwn(PREVIEW_CARDS, url.pathname)) return mediaNotFound();
  const card = PREVIEW_CARDS[url.pathname];
  const db = catalogDb(env);
  if (!db || !card.owners.length) return mediaNotFound();
  try {
    // No Worker memory cache here. Require every contributor to be granted for each GET or HEAD.
    const approved = await db.prepare(
      `SELECT code FROM students WHERE consent_status = 'granted' AND code IN (${card.owners.map(() => "?").join(",")})`
    ).bind(...card.owners).all();
    if (approved.success !== true || !Array.isArray(approved.results)) return mediaNotFound();
    const codes = new Set(approved.results.map((row) => row.code));
    if (!card.owners.every((code) => codes.has(code))) return mediaNotFound();
    const bytes = Uint8Array.from(atob(card.jpeg), (c) => c.charCodeAt(0));
    return new Response(request.method === "HEAD" ? null : bytes, {
      headers: {
        "Content-Type": "image/jpeg", "Content-Length": String(bytes.length),
        "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff",
        "X-Robots-Tag": "noindex, nofollow",
      },
    });
  } catch (_) {
    return mediaNotFound();
  }
}

async function mediaResponse(request, env, url) {
  if (request.method !== "GET" && request.method !== "HEAD") {
    return new Response("Method not allowed", { status: 405, headers: { allow: "GET, HEAD" } });
  }
  if (!env.MEDIA) return mediaNotFound();
  let key;
  try { key = decodeURIComponent(url.pathname.slice("/media/".length)); } catch (_) { return mediaNotFound(); }
  if (!MEDIA_KEY.test(key) || key.includes("..") || key.includes("//") || key.startsWith("_")) return mediaNotFound();
  // The old collage has no complete per-contributor consent metadata. Do not serve
  // it on preview, including encoded R2 keys. Do not modify or delete shared objects.
  if ((url.hostname === PREVIEW_SHARE_HOST || url.hostname === PREVIEW_SHARE_ALIAS ||
       Object.keys(PREVIEW_CARDS).length > 0) &&
      LEGACY_PREVIEW_CARDS.has(key)) return mediaNotFound();
  const index = await mediaIndex(env);
  if (!index || !Object.prototype.hasOwnProperty.call(index, key)) return mediaNotFound();
  const owner = index[key];
  if (owner !== null && !(await grantedStudents(env)).has(owner)) return mediaNotFound();

  const headers = new Headers();
  const type = typeFor(key);
  if (!type) return mediaNotFound();
  headers.set("Content-Type", type);
  headers.set("Cache-Control", "public, max-age=3600");
  headers.set("X-Content-Type-Options", "nosniff");
  headers.set("Accept-Ranges", "bytes");

  if (request.method === "HEAD") {
    const head = await env.MEDIA.head(key);
    if (!head) return mediaNotFound();
    headers.set("ETag", head.httpEtag);
    headers.set("Content-Length", String(head.size));
    return new Response(null, { status: 200, headers });
  }
  const obj = await env.MEDIA.get(key, { onlyIf: request.headers, range: request.headers });
  if (!obj) return mediaNotFound();
  headers.set("ETag", obj.httpEtag);
  if (!("body" in obj) || obj.body === undefined) return new Response(null, { status: 304, headers });
  let status = 200;
  let length = obj.size;
  // R2 reports a range even when no Range header was sent, so only answer 206 when one was.
  if (obj.range && request.headers.has("range")) {
    const r = obj.range;
    let offset = r.offset || 0;
    length = r.length !== undefined ? r.length : obj.size - offset;
    if (r.suffix !== undefined) { length = Math.min(r.suffix, obj.size); offset = obj.size - length; }
    status = 206;
    headers.set("Content-Range", `bytes ${offset}-${offset + length - 1}/${obj.size}`);
  }
  headers.set("Content-Length", String(length));
  return new Response(obj.body, { status, headers });
}

// Hosts that should permanently land on the production apex. Preview hosts
// (preview.itsastudio.org and home-art-studio-ai-preview.smartclaw.workers.dev)
// are not in this list and are unaffected.
const CANONICAL_HOST = "itsastudio.org";
const REDIRECT_HOSTS = new Set([
  "www.itsastudio.org",
  "home-art-studio-ai.smartclaw.workers.dev"
]);

function canonicalRedirect(request) {
  const url = new URL(request.url);
  const host = (request.headers.get("host") || url.hostname).split(":")[0].toLowerCase();
  if (!REDIRECT_HOSTS.has(host)) return null;
  const dest = new URL(url);
  dest.protocol = "https:";
  dest.hostname = CANONICAL_HOST;
  dest.port = "";
  return new Response(null, { status: 301, headers: { location: dest.toString(), "cache-control": "public, max-age=3600" } });
}

export default {
  async fetch(request, env) {
    const redirected = canonicalRedirect(request);
    if (redirected) return redirected;
    const url = new URL(request.url);
    if (url.pathname === "/api" || url.pathname.startsWith("/api/")) {
      if (url.pathname.startsWith("/api/catalog")) {
        const cat = await catalogApi(request, env, url);
        if (cat) return cat;
      }
      return api(request, env, url);
    }
    // Future-proof: raw / original keys must never be served, even if an
    // R2 binding is added later. Public paintings live under /assets/.
    const leaf = (url.pathname.split("/").pop() || "").toLowerCase();
    if (
      url.pathname === "/originals" ||
      url.pathname.startsWith("/originals/") ||
      url.pathname === "/media/originals" ||
      url.pathname.startsWith("/media/originals/") ||
      /.+-source\.(jpe?g|png|webp)$/.test(leaf)
    ) {
      return new Response("Not found", { status: 404, headers: { "content-type": "text/plain; charset=utf-8" } });
    }
    if (url.pathname === "/preview-share" || url.pathname.startsWith("/preview-share/")) {
      return previewShareResponse(request, env, url);
    }
    if (url.pathname.startsWith("/media/")) {
      return mediaResponse(request, env, url);
    }
    const res = await env.ASSETS.fetch(request);
    const type = typeFor(url.pathname);
    if (!type) return res;
    const headers = new Headers(res.headers);
    headers.set("Content-Type", type);
    return new Response(res.body, {
      status: res.status,
      statusText: res.statusText,
      headers,
    });
  },
  async scheduled(event, env) {
    if (!env.DB) return;
    await cleanup(env);
  },
};
