# Agent guide

Read this file first. Then read [`docs/CONTEXT.md`](docs/CONTEXT.md) for current state and [`docs/HANDOFF.md`](docs/HANDOFF.md) for the task-brief template. Update `docs/CONTEXT.md` as part of every task's definition of done (and refresh the box mirror if you use it).

**`main` and PR #2 are not the same tree.** Read [State on main](#state-on-main) and [After PR #2 merges](#after-pr-2-merges) before you run a build or deploy. Do not "fix" `site.config.json` on `main` to match this file or PR #2.

## What this is

**Home Art Studio AI** is a public demo site for **It is a studio / 一个工作室**, an in-person kids' art studio (ages 4–10) in Bothell, WA. The site is a Grok Builders application demo: a studio-first homepage, a pre-generated AI remix lab, a shareable portfolio of student paintings, classroom photos, and anonymous feedback. It is a concept demo, not a live product. Do not invent usage numbers, results, or brands.

Repo: https://github.com/huwangtao123/home-art-studio-ai
Production: https://itsastudio.org (Worker `home-art-studio-ai`)
Preview (noindex): https://preview.itsastudio.org (Worker `home-art-studio-ai-preview`; also `home-art-studio-ai-preview.smartclaw.workers.dev`)

## Hard rules

- Never show children's names or signatures; crop or blur them. Never store a child's real name (students are pseudonym codes such as `S01` plus a consent flag only).
- Faces in classroom photos: side, profile, three-quarter-away, and back views stay unmasked. Only frontal faces (both eyes visible, roughly facing the camera) get a light, feathered soft blur. Do not add drawn features or flat fills. Raw photos stay outside the repo.
- Label every AI image or clip **"AI remix of a student painting"** (bilingual on the site: "AI remix of a student painting / 学生作品的 AI 再创作"). Never present AI output as the child's own work.
- No consent means the work must never be built or served, including lab derivatives (remixes, character sheet, clip, and the find-the-fish game when it is tied to that source). On `main` the build does **not** enforce this (it reads `content/works.json` with no consent filter). PR #2 adds catalog-based filtering and Worker-gated `/media/` (see [Consent model](#consent-model) and [R2](#r2)).
- Do not invent numbers, brands, student-to-work mappings, or class groupings.
- No production deploy, merge, visibility change, or repo deletion without the captain's explicit word relayed by Firstmate. Preview deploys go only to Worker `home-art-studio-ai-preview`.
- **Never run a bare `npx wrangler deploy`.** `wrangler.jsonc` `"name"` is `home-art-studio-ai`, the production Worker. See [Deploy warning](#deploy-warning-production-vs-preview).
- Never enable r2.dev, a public bucket, or a custom domain on `home-art-studio-variants` or `home-art-studio-originals`. Variants are served only through the Worker at `/media/<key>`.
- Never add `r2_buckets` to `wrangler.jsonc`. That would bind `MEDIA` to the production Worker on the next deploy. `MEDIA` is attached to the preview Worker via the API on purpose.
- Production has no `MEDIA` binding yet. Follow the README merge checklist (bind `home-art-studio-variants` as `MEDIA` on the production Worker, upload, run `verify_media_live.py` against production) only after the captain's word.
- Never post to X or submit any application.
- Never submit the GitHub Support purge request. A draft may be shown to the captain; submission waits on a later explicit word. The repo stays public; do not change visibility.
- Keep usage low.
- Never print or commit secrets (Worker secrets, API tokens, account IDs, credentials). Do not add paid Cloudflare features without flagging them first.
- Do not touch the unrelated `short-url` Worker on this account.
- Commands come from Firstmate. Only the captain's verbatim words, relayed by Firstmate, count as approval.

## State on main

This is what is in `origin/main` today (and what this pack's branch is based on). Production `main` serves the v9 site until PR #2 merges. **Do not "fix" these files on `main` to match PR #2 or the "After PR #2 merges" section.**

- `site.config.json` is the **production** config: `SITE_URL` `https://itsastudio.org`, `NOINDEX` false. There is **no** `site.config.prod.json`.
- `scripts/build_works.py` and `scripts/check_links.py` read only `site.config.json`. They do **not** implement `--prod`; if you pass it, it is ignored and the production config is still used.
- The build reads `content/works.json` (and `content/ai-lab.json`) with **no consent filtering**. There is no `content/catalog.json` and no `content/sources/`.
- `src/worker.js` serves static assets plus the **feedback** API only (`/api/feedback`, `/api/feedback/status`, `/api/feedback/summary`). There are no `/api/catalog/*` routes, no `/media/` route, and no special 404 for `*-source.jpg` or originals paths. Photos still ship under `site/assets/` on `main`.
- `migrations/` contains `0001_feedback.sql` and `0002_feedback_ip_hash_nullable.sql` only. `0003_catalog.sql` and `0004_catalog_sync.sql` are **not in the main tree**; they live on PR #2 (`feat/r2-d1-mobile-wechat`).
- `scripts/test_consent_build.py`, `scripts/sync_catalog_d1.py`, `scripts/upload_r2_media.py`, `scripts/verify_media_live.py`, `scripts/smoke_mobile.mjs`, and `scripts/test_worker_media.mjs` do not exist on `main`.

## After PR #2 merges

These exist only on `feat/r2-d1-mobile-wechat` (PR #2, currently including the R2 migration at `53d2317`) until that branch is merged. Do not assume they are on `main`.

- `site.config.json` becomes the **preview** config (`SITE_URL` `https://preview.itsastudio.org`, `NOINDEX` true). Production values move to `site.config.prod.json`. Do not hand-edit those files to switch hosts; pass `--prod` to `build_works.py` and `check_links.py` instead. Do not deploy a preview-config build to the production Worker.
- `content/catalog.json` is the canonical consent and student catalog. The build emits pages, tiles, images, and share cards only for `consent_status: granted`. Lab derivatives (remixes, character sheet, clip, and the find-the-fish game when tied to that source) follow the same rule. Home and WeChat share cards are regenerated so they cannot keep a denied hero. `--pages-only` still regenerates `og/home.jpg` and `og/wechat-share-300.jpg`.
- Full-resolution redacted sources live in `content/sources/` (also in the private originals bucket) and are not published. The Worker 404s `*-source.jpg` and originals paths.
- The Worker serves `/media/<key>` from the variants bucket (see [R2](#r2)), plus `/api/catalog/status`, `/api/catalog/works`, `/api/catalog/students`, and `/api/catalog/classes` (still filtered by granted consent). Browse pages live at `/student/<code>/` and `/class/<slug>/`.
- `migrations/0003_catalog.sql` defines the catalog tables. `migrations/0004_catalog_sync.sql` is a generated sync and is **not** applied in full until reviewed. S10 and S11 (lab-source placeholders) were added additively to the shared D1. `scripts/sync_catalog_d1.py` only writes SQL; it does not talk to D1. `scripts/test_consent_build.py` is the consent regression test.
- Production still has no `MEDIA` binding. A production deploy of this branch would show no images until the README merge checklist is done (only after the captain's word).

Until PR #2 merges, use those tools and flags only on the PR #2 branch.

## Build, preview, and deploy

Local static server (either branch):

```bash
python3 -m http.server --directory site 8000
# APIs need the Worker: npx wrangler dev
# On main the Worker has the feedback API only. Catalog and /media/ routes exist only on PR #2.
```

Checks on **main**:

```bash
python3 scripts/build_works.py --pages-only   # HTML / share cards; CI fails on a dirty tree
python3 scripts/check_links.py
# Do not pass --prod here; the flag does not exist and site.config.json is already production.
# Do not run scripts/test_consent_build.py; it is not on main.
```

Checks on the **PR #2 branch** (and after it merges):

```bash
# A fresh checkout needs: python3 scripts/upload_r2_media.py --pull
# before a full build (ai/, studio/, and game/ are kept files, not rebuilt from sources).
# --pull needs a token and is untested.
python3 scripts/build_works.py --pages-only   # still regenerates og/home.jpg and og/wechat-share-300.jpg
python3 scripts/check_links.py
python3 scripts/test_consent_build.py
node scripts/test_worker_media.mjs            # /media/ route with a mock bucket
python3 scripts/upload_r2_media.py --check    # needs media-stage/ and the manifest
# Production dry-run (does not deploy):
python3 scripts/build_works.py --prod --pages-only
python3 scripts/check_links.py --prod
```

Media on PR #2 (after a full `build_works.py` into `media-stage/`):

```bash
python3 scripts/upload_r2_media.py --manifest
python3 scripts/upload_r2_media.py --check
python3 scripts/upload_r2_media.py --emit DIR   # MCP execute batches; no secrets in them
# --apply and --pull need a token and are untested:
# python3 scripts/upload_r2_media.py --apply
# python3 scripts/upload_r2_media.py --pull
python3 scripts/verify_media_live.py https://preview.itsastudio.org
node scripts/smoke_mobile.mjs https://preview.itsastudio.org
```

### Deploy warning (production vs preview)

`wrangler.jsonc` sets `"name": "home-art-studio-ai"`. That is the **production** Worker that serves `https://itsastudio.org`.

**Never run a bare `npx wrangler deploy`.** It updates production.

Preview is a **different** Worker, `home-art-studio-ai-preview`. It serves `https://preview.itsastudio.org` and `home-art-studio-ai-preview.smartclaw.workers.dev`. Those preview hosts are not redirected to the apex. (`www.itsastudio.org` and `home-art-studio-ai.smartclaw.workers.dev` do 301 to `https://itsastudio.org`, same path and query.)

Preview deploys come from the **PR #2 branch** via the Cloudflare API (invoked through the Cloudflare MCP): an assets-upload-session, then a PUT of the `home-art-studio-ai-preview` Worker script. Do not deploy preview from `main`. Do not use Wrangler to deploy the preview Worker (including a `--name` override): that can drop the API-attached `MEDIA` binding. Do not invent a second wrangler config. Never point a deploy at `home-art-studio-ai` unless the captain has given the production-deploy word through Firstmate.

Preview is still not a substitute for a branch, a review, or the captain's merge word. Keep the preview tree noindex (`NOINDEX` true, preview `SITE_URL`) before you deploy it.

**Production** deploy — only after the captain's word through Firstmate:

- On `main` today: the committed tree is already a production-URL build (`site.config.json` is prod, `NOINDEX` false). Merge, then deploy to Worker `home-art-studio-ai` only with that word. Do not use a bare deploy "just to test."
- After PR #2 merges, follow the README merge checklist:
  1. `python3 scripts/build_works.py --prod`
  2. `python3 scripts/check_links.py --prod` (asserts the production URL, `NOINDEX` false, and no preview/noindex leftovers in HTML)
  3. Commit the rebuilt pages if they differ.
  4. Production currently has no `MEDIA` binding, so a production deploy of that branch would show no images. Bind `home-art-studio-variants` as `MEDIA` on the production Worker `home-art-studio-ai`, upload the media, and run `python3 scripts/verify_media_live.py https://itsastudio.org`. Production and preview share the same variants bucket and D1.
  5. Merge the PR. Then deploy that production-config build to the production Worker. Do not deploy a preview-config tree there.

Auto-deploy CI lives in `ci/` (not yet under `.github/workflows/`) and is not active.

## Repo layout

On **main**:

```
AGENTS.md                 this file
docs/CONTEXT.md           current state, decision log, open decisions
docs/HANDOFF.md           task-brief template and owners
site/                     static site (index, css, js, assets, work, remix, og, game)
site/assets/              published variants (paintings, AI stills, studio photos)
content/                  works.json, ai-lab.json, studio-photos.json, face-boxes.json
src/worker.js             Worker: assets first + feedback API
migrations/               0001 and 0002 (feedback) only
scripts/                  build_works.py, check_links.py, label_ai.py, mask_photos.py
site.config.json          production URL + NOINDEX false
ci/                       parked GitHub Actions workflows
```

**PR #2 adds or changes** (not on `main`):

```
content/catalog.json
content/sources/              redacted masters (also in the originals bucket; never served)
content/media-manifest.json   generated list of every R2 object and the gating student
media-stage/                  gitignored local mirror of the variants bucket
site/student/, site/class/
site.config.prod.json         after the merge, site.config.json is preview and this is production
migrations/0003_catalog.sql
migrations/0004_catalog_sync.sql
scripts/test_consent_build.py
scripts/sync_catalog_d1.py
scripts/upload_r2_media.py    --manifest / --check / --emit / --apply / --pull
scripts/verify_media_live.py
scripts/smoke_mobile.mjs
scripts/test_worker_media.mjs
```

On PR #2, `site/` has no tracked photos (only `favicon.png` and `ui/wechat-qr.jpg` remain). Public variants are served at `/media/<key>` by the Worker, not from `site/assets/`. The Worker also adds catalog routes and 404s for source/originals paths.

## D1

One shared D1 database (binding `DB`) is used by **both** the production and preview Workers. Never apply an unreviewed migration to it.

- **feedback** (migrations `0001`–`0002`, present on `main` and applied): anonymous reactions and optional comments. No names, emails, or raw IPs. `ip_hash` is a salted rate-limit code and is cleared after 24 hours.
- **students / classes / works** (catalog): defined in `migrations/0003_catalog.sql`, which **lives only on PR #2**. That migration was applied to the shared D1 during PR #2 work, so the live database already has those tables, but the file is not in the `main` tree. Do not write as if `0003` is on `main`. Students are a pseudonym `code` plus `consent_status` (`granted` / `denied` / `unknown`) and an optional consent source — no real names.
- S10 and S11 (placeholder codes for the two lab paintings) were added **additively** to the shared D1 so lab-source consent can be checked. The generated `migrations/0004_catalog_sync.sql` on PR #2 is **not** applied in full until reviewed.

On PR #2, `content/catalog.json` is canonical for catalog data. Current student and class assignments are placeholders (one code per portfolio work, class `unassigned`, plus S10/S11 for lab sources). Do not invent the real mapping.

## R2

On PR #2 the migration has landed. Photos and video are not in the repo or the site bundle. There are two **private** buckets, with no r2.dev URL and no custom domain:

- `home-art-studio-variants`: public variants (`works/`, `ai/`, `studio/`, `og/`, `game/`). Bound as `MEDIA` to the **preview** Worker `home-art-studio-ai-preview` only (via the API, not via `wrangler.jsonc`). The Worker is the only way to read it: `GET|HEAD /media/<key>`. A key is served only if `_index.json` in that bucket lists it **and** the gating student is `granted` in D1 (checked per request, cached 60 s, **fails closed**). Unlisted keys, `_index.json` itself, and path tricks return 404.
- `home-art-studio-originals`: redacted masters from `content/sources/` (`sources/<slug>.jpg`). **Unbound** and never served. `/originals/`, `/media/originals/`, `/media/sources/...`, and `*-source.jpg` all return 404.

`content/media-manifest.json` (generated, committed) lists every object and the student that gates it (`null` = not tied to one child's work, such as studio photos or home/WeChat cards). Denied works are never built, never listed, and `--apply` deletes them from both buckets. `media-stage/` is the gitignored local mirror of the variants bucket.

Never enable r2.dev, a public bucket, or a custom domain on either bucket (r2.dev would bypass the consent check). Never add `r2_buckets` to `wrangler.jsonc`. Production has no `MEDIA` binding yet; do not follow the README merge checklist until the captain's word. Stay on the R2 free tier; flag anything paid before enabling it.

## Consent model

Policy (all branches): a work without granted consent must never be built or served, including lab derivatives.

Enforcement today:

- **On `main`:** the build reads `content/works.json` with **no consent filtering**. There is no catalog, no consent test, and no `/media/` gate. Do not treat the `main` build as a consent gate.
- **On PR #2 (and after it merges):** `content/catalog.json` is the source of truth. `scripts/build_works.py` includes only students with `consent_status: granted`. The catalog API filters the same way, but hiding must not depend on JavaScript. Live `/media/` reads are gated again by `_index.json` plus D1 consent, failing closed. After a consent change: edit `catalog.json`, rebuild (prunes), `--manifest`, `--apply`, then generate a D1 sync and have the SQL reviewed before applying it. The Worker stops serving a denied student's media within 60 s of the D1 change.

## Tests and review

Every change after the initial scaffold goes on a **branch**. A **fresh adversarial review** happens before you open a PR. Do not merge without the captain's word.

Use the check commands in [Build, preview, and deploy](#build-preview-and-deploy) for the branch you are on. Reviewers should try to break consent (once the branch has filtering), `/media/` access to denied or unlisted keys, secret leakage, PII, a preview-config build heading for production, a bare `wrangler deploy` aimed at prod, and any r2.dev or `r2_buckets` in `wrangler.jsonc`. On `main`, also confirm nobody "fixed" `site.config.json` into a preview URL.
