# Home Art Studio AI

A demo for an in-person kids' art studio: **a studio-first homepage with a hands-on AI remix lab right under the hero, a shareable portfolio of student paintings, real classroom photos, and an anonymous feedback widget.** The homepage markets the real studio (It is a studio, Bothell, WA): a framed student work as the hero, then a full-width "AI remix lab" where visitors pick a painting, tap through AI styles with a before/after slider, meet a character drawn from the painting, watch a short clip and share or save their favorite remix. Below it: the portfolio (each painting has its own shareable page and card), classroom photos (frontal faces softly blurred), classes, WeChat contact and feedback. English and Chinese are available from a language toggle.

Built as a demo for a Grok Builders application. It is a concept demo, not a live product, and it claims no usage numbers or results.

The real studio behind the demo is **It is a studio / 一个工作室**, a kids' art studio in Bothell, WA. Facts on the Studio section come from the public repo <https://github.com/huwangtao123/bothellstudio>.

## What the demo shows

1. **Hero**: the studio, a framed student painting, a WeChat CTA, and a link down to the AI lab.
2. **AI remix lab** (`#ai`, right after the hero): two student paintings that are *not* in the hero or portfolio ("Three cats on pink", "Calico cat on coral"). Pick a painting, pick a style (gouache picture book / clay stop-motion / risograph, or clay relief / watercolor), drag the before/after slider, then share, copy the link or save that remix. Each remix has its own page `/remix/<name>/` and 1200x630 share card `og/remix-<name>.jpg`. Then meet **Hoodie / 兜兜**, a character sheet drawn from the red cat in the green hood, and a 10-second clip (original painting, three AI looks, the character). The find-the-fish game link lives in the lab. Everything is pre-generated; **there are no uploads**, so no photos of children are ever collected.
3. **Portfolio**: nine redacted student paintings (the hero painting is also in the portfolio grid, so browse-by-student can find it), each with `/work/<slug>/` and a share card.
4. **The real studio**: six classroom photos, classes for ages 4-6, 7-10 and 11+, small groups, WeChat QR.
5. **Browse**: filter the portfolio by placeholder student code (S01–S09) or by class (currently Unassigned). Consent is applied at build time: pages, OG cards, tiles and images are only generated for students with `consent_status: granted`. The catalog API also filters the same way, but the static site does not depend on JavaScript to hide works.
6. **Feedback**: one-tap reactions (❤️ / 🙂 / 🤔), an optional comment (max 500 characters), which section it is about, the page and the language. No names, emails or other personal data.
7. **Play**: Find the fish among the lanterns / 灯笼里找小鱼 (`site/game/`).

## AI labeling and privacy rules

- Every AI image and clip carries the visible bilingual line **"AI remix of a student painting / 学生作品的 AI 再创作"**, burned into the file by `scripts/label_ai.py` and repeated on the page (12 px or larger).
- AI output is never presented as the child's own work. Source paintings are labeled "Original / 原作" and kept in `content/sources/` (not published). Public 640/748 variants and share cards are built from those sources into `media-stage/` and served from R2 at `/media/`. The Worker also returns 404 for any `*-source.jpg` request.
- Paintings are shared with parent consent and lightly retouched to remove names, signatures and dates. Pages say "Student work · shared with parent consent / 学生作品 · 经家长同意分享". Only the redacted copies are in this repo.
- **Faces in the classroom photos**: only FRONTAL faces (both eyes visible, roughly facing the camera) are treated. `scripts/mask_photos.py` applies a soft, feathered local blur over the eyes, nose and mouth, strong enough that those features are not distinguishable, while keeping the photo's skin tone and lighting. There are no drawn features and no flat fills. Profiles, side views, three-quarter-away and turned-away faces, back views, hair, and the adult partial profile are left untouched. This runs locally (OpenCV + Pillow); no photo is sent to any AI or outside service. Per-face `mode` (`soft_blur` or `none`), boxes and cores are in `content/face-boxes.json`. Photos that show a house exterior, deck, kitchen or other residential details are not used.
- Raw photos are never committed. They live outside the repo (default `/workspace/fm-20261204-04-art-demo/raw/`, override with `RAW_DIR`). `scripts/mask_photos.py` regenerates `media-stage/studio/` and the v9 review copies (`preview/v9-faces-<slug>-after.jpg`, `-before.jpg` which is the v8 cartoon version and never a raw face, `v9-faces-zoom-<slug>.jpg`, `v9-faces-contact-sheet.jpg`).
- AI stills were made with Grok Imagine from the redacted paintings only (never from photos). The clip is assembled locally from those stills by `scripts/label_ai.py` (ffmpeg). No child's voice is used.
- The character name "Hoodie / 兜兜" is invented. It is never a student's name, and it is not an existing character.

## Build

- `content/works.json`: portfolio works and the hero. `content/ai-lab.json`: the AI lab paintings, remixes, character and clip. `content/catalog.json`: the canonical consent and student catalog (portfolio works plus `lab_sources` and `game.from`). `content/sources/`: full-resolution source paintings, not published.
- `scripts/label_ai.py`: burns the AI label into the Grok Imagine stills (kept outside the repo in `AI_SRC`) and builds the clip.
- `scripts/build_works.py`: responsive images, share cards, `/work/<slug>/` and `/remix/<name>/` pages, and the `<!-- gen:... -->` blocks in `site/index.html` (og, hero, works, studio-photos, ailab, feedback). `--pages-only` rebuilds the HTML and always refreshes `og/home.jpg` and `og/wechat-share-300.jpg` (written only when the bytes change, so CI `git diff` stays clean). Full-resolution `*-source.jpg` files are never copied into `site/`.
- `site.config.json`: preview config (`SITE_URL` `https://preview.itsastudio.org`, `NOINDEX` true). `site.config.prod.json` holds the production values (`https://itsastudio.org`, `NOINDEX` false). Do not hand-edit these when switching; pass `--prod` to the build and check scripts. Do not deploy a preview-config build to the production Worker. The Worker 301s `www.itsastudio.org` and `home-art-studio-ai.smartclaw.workers.dev` to `https://itsastudio.org` (same path and query). Preview hosts are not redirected.

### Updating media

```bash
python3 scripts/build_works.py                # full build into media-stage/ (needs --pull on a fresh box)
python3 scripts/upload_r2_media.py --manifest # rewrite content/media-manifest.json
python3 scripts/upload_r2_media.py --check    # media-stage and masters match the manifest and consent
python3 scripts/upload_r2_media.py --apply    # network: upload, write _index.json, delete anything not in the manifest
#   or: --emit DIR  writes batches for the Cloudflare MCP `execute` tool (no secrets in them)
python3 scripts/verify_media_live.py https://preview.itsastudio.org   # every manifest variant 200, originals 404
node scripts/smoke_mobile.mjs https://preview.itsastudio.org          # phone + WeChat UA: images render
```

After a consent change: edit `content/catalog.json`, rebuild (prunes), `--manifest`, `--apply`, then `scripts/sync_catalog_d1.py` so D1 matches. The Worker stops serving a denied student's media within 60 s of the D1 change.

### Merge to production

1. `python3 scripts/build_works.py --prod` (loads `site.config.prod.json`; nobody hand-edits `SITE_URL` / `NOINDEX`).
2. `python3 scripts/check_links.py --prod` (asserts `SITE_URL == https://itsastudio.org`, `NOINDEX` is false, and no `site/**/*.html` contains `preview.itsastudio.org` or `noindex`).
3. Commit the rebuilt pages if they differ.
4. **Merge checklist (R2)**: production currently has no `MEDIA` binding, so a production deploy of this branch would show no images. Before it, bind `home-art-studio-variants` as `MEDIA` on the production Worker `home-art-studio-ai`, upload the media (`--apply`), and run `verify_media_live.py https://itsastudio.org`. Production and preview share the same bucket and D1.
5. Merge the PR. Then deploy that production-config build to the production Worker. Do not deploy a preview-config tree there.

- `site/js/ailab.js`: the lab. Its images and clip load only when the block nears the viewport, so the first load on a phone stays under about 300 KB.
- `site/js/share.js`: Web Share on touch devices (with the image file where supported), copy-link elsewhere. Share URLs are built at runtime from `location.origin` + `data-share-path`.
- `site/js/feedback.js`: the feedback widget.

## Feedback and catalog APIs

`src/worker.js` runs first and serves:

- `GET /api/feedback/status`: `{ enabled: true }` only when the D1 binding `DB` exists. The on-page form stays hidden until this returns enabled, so a production deploy without D1 does not show a broken form.
- `POST /api/feedback`: JSON `{reaction: love|like|unsure, section, page, lang: en|zh, comment?, hp_note}` (`hp_note` is a hidden honeypot; if filled, the request is accepted and dropped). `page` must be one of the known site routes. Same-origin only, body at most 4 KB, comment at most 500 characters, emails and phone numbers in comments replaced with `[removed]`. Per-visitor rate limit: 5 per 10 minutes, keyed by a salted SHA-256 of the IP (secret `FEEDBACK_SALT`); the raw IP is never stored and that anonymous code is cleared after 24 hours. Global cap: 500 new rows in any 24 hours. Rows older than 180 days are deleted.
- `GET /api/feedback/summary?days=30`: totals by reaction, section and language plus the 50 latest comments. Needs `Authorization: Bearer <FEEDBACK_READ_TOKEN>` (compared via SHA-256 digests).
- Storage: one D1 database bound as `DB` (schema in `migrations/`). Feedback and the student/class/works catalog share it. **`content/catalog.json` is the single source of truth.** Consent is enforced at **build time** (`scripts/build_works.py` includes only students with `consent_status: granted`; a `works.json` row with no catalog row fails the build) and again in the catalog API. Portfolio works, AI lab sources, remixes, the character sheet, the clip, and the find-the-fish game (via `catalog.game.from`) all follow that granted-only rule. After a consent change, run `python3 scripts/sync_catalog_d1.py --out migrations/0004_catalog_sync.sql` to generate an UPDATE migration so D1 can be made to match; review the SQL and do not apply it blindly to the shared database. The script never talks to D1. Lab paintings are not inserted into the `works` table (the public catalog API stays portfolio-only). `scripts/test_consent_build.py` flips the hero student and one lab-source student to denied in temp copies, asserts that `og/home.jpg` and `og/wechat-share-300.jpg` change and the hero falls back to a granted work, and expects zero references to the denied slugs. Student rows use pseudonym codes such as S01, never real names. The current works are placeholders (one student code per work, class Unassigned) because we do not yet know which child made which piece. S10 and S11 are placeholders for the two lab paintings.
- **Media storage (R2)**: photos and video are not in the repo or the site bundle. Two private buckets, free tier, no r2.dev public URL and no custom domain:
  - `home-art-studio-variants`: every public variant (`works/`, `ai/`, `studio/`, `og/`, `game/`). Bound as `MEDIA` to the **preview** Worker `home-art-studio-ai-preview` only. The Worker serves `GET|HEAD /media/<key>` (content type from the extension, `ETag`, 304, `Range`, `Cache-Control: public, max-age=3600`). I chose the Worker binding over r2.dev because r2.dev is a public, rate-limited, uncacheable dev URL that would bypass the consent check; a binding keeps every read behind this code.
  - `home-art-studio-originals`: the redacted masters from `content/sources/` (`sources/<slug>.jpg`). Not bound to any Worker, so no route can read it; `/originals/`, `/media/originals/`, `/media/sources/...` and `*-source.jpg` all return 404.
  - Consent: a key is served only if `_index.json` (in the variants bucket, generated from the manifest) lists it **and** the student that gates it is `granted` in D1 (checked per request, cached 60 s, fails closed). Unlisted keys, `_index.json` itself and path tricks return 404. Denied works are also never built, never in `content/media-manifest.json`, and `--apply` deletes them from both buckets.
  - `content/media-manifest.json` (generated, committed) lists every object: key, bytes, sha256, content type, width/height and the gating student code. CI has no photos, so `--pages-only` and `check_links.py` read sizes and keys from it.
  - `media-stage/` (gitignored) is the local mirror of the variants bucket. `build_works.py` fills `works/`, `og/` and `ai/orig-*` from `content/sources/`; `ai/` stills, `studio/` and `game/` are kept files that are not rebuilt, so on a fresh box run `python3 scripts/upload_r2_media.py --pull` first (needs `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`).
  - Only two small non-photo UI files stay in `site/`: `favicon.png` and `ui/wechat-qr.jpg`. `check_links.py` fails if any other image or video appears under `site/`.
- Cron `15 * * * *` clears stale feedback `ip_hash` values and rows older than 180 days.
- Catalog routes: `GET /api/catalog/status`, `GET /api/catalog/works` (optional `?student=S01` or `?class=unassigned`), `GET /api/catalog/students`, `GET /api/catalog/classes`. Browse pages live at `/student/S01/` and `/class/unassigned/`.

## Run locally

```bash
python3 -m http.server --directory site 8000
# http://localhost:8000  (the feedback API needs the Worker: npx wrangler dev)
```

## Checks and deploy

Hosted on **Cloudflare Workers with static assets** (`wrangler.jsonc` serves `./site`).

- `ci/check.yml` (to be moved to `.github/workflows/`) runs `scripts/check_links.py`, the `--pages-only` diff, `scripts/test_consent_build.py` (hero share-card hashes, hero fallback, one lab source, and the media manifest), `node scripts/test_worker_media.mjs` (the `/media/` route with a mock bucket), and a `--prod` dry-run in a temp copy (`build_works.py --prod --pages-only` then `check_links.py --prod`). On `main` it also runs `check_links.py --prod` against the committed tree, which fails if any HTML still has `preview.itsastudio.org` or `noindex`, or if `SITE_URL` is not `https://itsastudio.org`.
- `ci/deploy.yml` runs `wrangler deploy` on push to `main` (needs `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`). The workflow files sit in `ci/` because the push token cannot create workflows.

## Layout

```
site/                   static site: HTML, CSS, JS, favicon, ui/wechat-qr.jpg (no photos)
media-stage/            (gitignored) local mirror of the variants bucket: works/ ai/ studio/ og/ game/
content/sources/        redacted master paintings (also in the private originals bucket; never served)
content/media-manifest.json  generated list of every R2 object and the student that gates it
src/worker.js           Worker entry: static assets, feedback and catalog APIs, /media/ from R2; 404 for *-source.jpg
migrations/             D1 schema for feedback and the catalog; 0004 is a generated sync, not auto-applied
scripts/                build_works.py, check_links.py, upload_r2_media.py, verify_media_live.py, smoke_mobile.mjs, test_*.py|mjs, sync_catalog_d1.py, …
content/                catalog.json, works.json, ai-lab.json, studio-photos.json, face-boxes.json
ci/                     GitHub Actions workflows (check, deploy), not yet active
```
