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
- No consent means the work must never be built or served, including lab derivatives (remixes, character sheet, clip, and the find-the-fish game when it is tied to that source). On `main` the build does **not** enforce this (it reads `content/works.json` with no consent filter). PR #2 adds catalog-based filtering. See [Consent model](#consent-model).
- Do not invent numbers, brands, student-to-work mappings, or class groupings.
- No production deploy, merge, visibility change, or repo deletion without the captain's explicit word relayed by Firstmate. Preview deploys go only to Worker `home-art-studio-ai-preview`.
- **Never run a bare `npx wrangler deploy`.** `wrangler.jsonc` `"name"` is `home-art-studio-ai`, the production Worker. See [Deploy warning](#deploy-warning-production-vs-preview).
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
- `src/worker.js` serves static assets plus the **feedback** API only (`/api/feedback`, `/api/feedback/status`, `/api/feedback/summary`). There are no `/api/catalog/*` routes and no special 404 for `*-source.jpg` or originals paths.
- `migrations/` contains `0001_feedback.sql` and `0002_feedback_ip_hash_nullable.sql` only. `0003_catalog.sql` and `0004_catalog_sync.sql` are **not in the main tree**; they live on PR #2 (`feat/r2-d1-mobile-wechat`).
- `scripts/test_consent_build.py` and `scripts/sync_catalog_d1.py` do not exist on `main`.

## After PR #2 merges

These exist only on `feat/r2-d1-mobile-wechat` (PR #2) until that branch is merged. Do not assume they are on `main`.

- `site.config.json` becomes the **preview** config (`SITE_URL` `https://preview.itsastudio.org`, `NOINDEX` true). Production values move to `site.config.prod.json`. Do not hand-edit those files to switch hosts; pass `--prod` to `build_works.py` and `check_links.py` instead. Do not deploy a preview-config build to the production Worker.
- `content/catalog.json` is the canonical consent and student catalog. The build emits pages, tiles, images, and share cards only for `consent_status: granted`. Lab derivatives (remixes, character sheet, clip, and the find-the-fish game when tied to that source) follow the same rule. Home and WeChat share cards are regenerated so they cannot keep a denied hero.
- Full-resolution sources live in `content/sources/` and are not published. The Worker 404s `*-source.jpg` and originals paths.
- The Worker also serves `/api/catalog/status`, `/api/catalog/works`, `/api/catalog/students`, and `/api/catalog/classes` (still filtered by granted consent). Browse pages live at `/student/<code>/` and `/class/<slug>/`.
- `migrations/0003_catalog.sql` defines the catalog tables. `migrations/0004_catalog_sync.sql` is a generated sync and is **not** applied until reviewed. `scripts/sync_catalog_d1.py` only writes SQL; it does not talk to D1. `scripts/test_consent_build.py` is the consent regression test.

Until PR #2 merges, use those tools and flags only on the PR #2 branch.

## Build, preview, and deploy

Local static server (either branch):

```bash
python3 -m http.server --directory site 8000
# APIs need the Worker: npx wrangler dev
# On main the Worker has the feedback API only. Catalog routes exist only on PR #2.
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
python3 scripts/build_works.py --pages-only
python3 scripts/check_links.py
python3 scripts/test_consent_build.py
# Production dry-run (does not deploy):
python3 scripts/build_works.py --prod --pages-only
python3 scripts/check_links.py --prod
```

### Deploy warning (production vs preview)

`wrangler.jsonc` sets `"name": "home-art-studio-ai"`. That is the **production** Worker that serves `https://itsastudio.org`.

**Never run a bare `npx wrangler deploy`.** It updates production.

Preview is a **different** Worker, `home-art-studio-ai-preview`. It serves `https://preview.itsastudio.org` and `home-art-studio-ai-preview.smartclaw.workers.dev`. Those preview hosts are not redirected to the apex. (`www.itsastudio.org` and `home-art-studio-ai.smartclaw.workers.dev` do 301 to `https://itsastudio.org`, same path and query.)

How preview has actually been deployed: by targeting the script named `home-art-studio-ai-preview` through the Cloudflare API, invoked via the Cloudflare MCP — an assets-upload-session, then a PUT of that Worker script. A Wrangler `--name home-art-studio-ai-preview` override would also aim at that Worker, but that is not the path that has been used here. Do not invent a second wrangler config or extra flags. Never point a deploy at `home-art-studio-ai` unless the captain has given the production-deploy word through Firstmate.

Preview is still not a substitute for a branch, a review, or the captain's merge word. Keep the preview tree noindex (`NOINDEX` true, preview `SITE_URL`) before you deploy it. On `main`, `site.config.json` is the production URL — do not hand-edit it to a preview URL on `main` just to deploy preview; use the PR #2 branch (where the default config is already preview) or an uncommitted, unpushed local override that you do not commit back to `main`.

**Production** deploy — only after the captain's word through Firstmate:

- On `main` today: the committed tree is already a production-URL build (`site.config.json` is prod, `NOINDEX` false). Merge, then deploy to Worker `home-art-studio-ai` only with that word. Do not use a bare deploy "just to test."
- After PR #2 merges: `python3 scripts/build_works.py --prod`, then `python3 scripts/check_links.py --prod` (asserts the production URL, `NOINDEX` false, and no preview/noindex leftovers in HTML). Commit the rebuilt pages if they differ, merge, then deploy that production-config build to Worker `home-art-studio-ai`. Do not deploy a preview-config tree there.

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

**PR #2 adds** (not on `main`): `content/catalog.json`, `content/sources/`, `site.config.prod.json`, `site/student/`, `site/class/`, `migrations/0003_catalog.sql`, `migrations/0004_catalog_sync.sql`, `scripts/test_consent_build.py`, `scripts/sync_catalog_d1.py`, catalog routes and source/originals 404s in `src/worker.js`. After the merge, `site.config.json` is the preview config and `site.config.prod.json` holds production.

## D1

One shared D1 database (binding `DB`) is used by **both** the production and preview Workers. Never apply an unreviewed migration to it.

- **feedback** (migrations `0001`–`0002`, present on `main` and applied): anonymous reactions and optional comments. No names, emails, or raw IPs. `ip_hash` is a salted rate-limit code and is cleared after 24 hours.
- **students / classes / works** (catalog): defined in `migrations/0003_catalog.sql`, which **lives only on PR #2**. That migration was applied to the shared D1 during PR #2 work, so the live database already has those tables, but the file is not in the `main` tree. Do not write as if `0003` is on `main`. Students are a pseudonym `code` plus `consent_status` (`granted` / `denied` / `unknown`) and an optional consent source — no real names.
- A later generated sync (`migrations/0004_catalog_sync.sql` on PR #2) is **not** applied until it is reviewed.

On PR #2, `content/catalog.json` is canonical for catalog data. Current student and class assignments are placeholders (one code per portfolio work, class `unassigned`, plus extra codes for lab sources). Do not invent the real mapping.

## R2

R2 is being wired on PR #2. The intended layout is a **private** prefix for originals and a **public** prefix for the resized variants the site serves. Do not document or assume bucket names, bindings, or URLs that are still in motion. Until that work lands, published images may still ship in `site/assets/`. Originals and `*-source.jpg` files must never be served. The Worker 404s for those paths exist **on PR #2 only**. Stay on the R2 free tier; flag anything paid before enabling it.

## Consent model

Policy (all branches): a work without granted consent must never be built or served, including lab derivatives.

Enforcement today:

- **On `main`:** the build reads `content/works.json` with **no consent filtering**. There is no catalog and no consent test. Do not treat the `main` build as a consent gate.
- **On PR #2 (and after it merges):** `content/catalog.json` is the source of truth. `scripts/build_works.py` includes only students with `consent_status: granted`. The catalog API filters the same way, but hiding must not depend on JavaScript. After a consent change: rebuild the site, generate a D1 sync, and have the SQL reviewed before applying it to the shared database.

## Tests and review

Every change after the initial scaffold goes on a **branch**. A **fresh adversarial review** happens before you open a PR. Do not merge without the captain's word.

Use the check commands in [Build, preview, and deploy](#build-preview-and-deploy) for the branch you are on. Reviewers should try to break consent (once the branch has filtering), secret leakage, PII, a preview-config build heading for production, and a bare `wrangler deploy` aimed at prod. On `main`, also confirm nobody "fixed" `site.config.json` into a preview URL.
