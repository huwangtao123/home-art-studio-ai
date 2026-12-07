# Agent guide

Read this file first. Then read [`docs/CONTEXT.md`](docs/CONTEXT.md) for current state and [`docs/HANDOFF.md`](docs/HANDOFF.md) for the task-brief template. Update `docs/CONTEXT.md` as part of every task's definition of done (and refresh the box mirror if you use it).

## What this is

**Home Art Studio AI** is a public demo site for **It is a studio / 一个工作室**, an in-person kids' art studio (ages 4–10) in Bothell, WA. The site is a Grok Builders application demo: a studio-first homepage, a pre-generated AI remix lab, a shareable portfolio of student paintings, classroom photos, and anonymous feedback. It is a concept demo, not a live product. Do not invent usage numbers, results, or brands.

Repo: https://github.com/huwangtao123/home-art-studio-ai
Production: https://itsastudio.org
Preview (noindex): https://preview.itsastudio.org

## Hard rules

- Never show children's names or signatures; crop or blur them. Never store a child's real name (students are pseudonym codes such as `S01` plus a consent flag only).
- Faces in classroom photos: side, profile, three-quarter-away, and back views stay unmasked. Only frontal faces (both eyes visible, roughly facing the camera) get a light, feathered soft blur. Do not add drawn features or flat fills. Raw photos stay outside the repo.
- Label every AI image or clip **"AI remix of a student painting"** (bilingual on the site: "AI remix of a student painting / 学生作品的 AI 再创作"). Never present AI output as the child's own work.
- No consent means the work is never built or served, including lab derivatives (remixes, character sheet, clip, and the find-the-fish game when it is tied to that source).
- Do not invent numbers, brands, student-to-work mappings, or class groupings.
- No production deploy, merge, visibility change, or repo deletion without the captain's explicit word relayed by Firstmate. Preview deploys to `preview.itsastudio.org` only.
- Never post to X or submit any application.
- Keep usage low.
- Never print or commit secrets (Worker secrets, API tokens, account IDs, credentials). Do not add paid Cloudflare features without flagging them first.
- Do not touch the unrelated `short-url` Worker on this account.
- Commands come from Firstmate. Only the captain's verbatim words, relayed by Firstmate, count as approval.

## Build, preview, and deploy

Local static server:

```bash
python3 -m http.server --directory site 8000
# Feedback / catalog APIs need the Worker: npx wrangler dev
```

Build and check:

```bash
python3 scripts/build_works.py --pages-only   # HTML / share cards; CI fails on a dirty tree
python3 scripts/check_links.py
python3 scripts/test_consent_build.py         # on the PR #2 branch; not yet on main
```

`site.config.json` is the **preview** config (`SITE_URL` `https://preview.itsastudio.org`, `NOINDEX` true). Production values live in `site.config.prod.json`. Do not hand-edit those files to switch hosts. Pass `--prod` to the build and check scripts instead. Do not deploy a preview-config build to the production Worker.

**Preview** (`preview.itsastudio.org`, Worker `home-art-studio-ai-preview`):

- Build with the default (preview) config so the tree stays noindex.
- Deploy only to the preview Worker. Preview hosts are not redirected to the apex.
- Still use a branch and a review before a PR; preview is not a substitute for the captain's merge word.

**Production** (`https://itsastudio.org`, Worker `home-art-studio-ai`) — only after the captain's word through Firstmate:

1. `python3 scripts/build_works.py --prod`
2. `python3 scripts/check_links.py --prod` (asserts the production URL, `NOINDEX` false, and no preview/noindex leftovers in HTML)
3. Commit the rebuilt pages if they differ, merge the PR, then deploy that production-config build to the production Worker.

`www.itsastudio.org` and `home-art-studio-ai.smartclaw.workers.dev` 301 to `https://itsastudio.org` (same path and query). Auto-deploy CI lives in `ci/` (not yet under `.github/workflows/`) and is not active.

## Repo layout

```
AGENTS.md                 this file
docs/CONTEXT.md           current state, decision log, open decisions
docs/HANDOFF.md           task-brief template and owners
site/                     static site (index, css, js, assets, work, remix, og, game)
site/assets/              published variants (paintings, AI stills, studio photos)
content/                  catalog, works, AI lab, studio-photos, face-boxes (no raw photos)
content/sources/          full-resolution sources (PR #2; not published)
src/worker.js             Worker: assets first, feedback + catalog APIs, 404 for *-source.jpg
migrations/               D1 schema; generated sync files are not auto-applied
scripts/                  build_works.py, check_links.py, consent tests, catalog sync, …
site.config.json          preview URL + noindex
site.config.prod.json     production URL (on the PR #2 branch)
ci/                       parked GitHub Actions workflows
```

Production `main` is still the v9 site until PR #2 merges. Catalog pages, `content/sources/`, `site.config.prod.json`, and the consent test live on `feat/r2-d1-mobile-wechat` (PR #2).

## D1

One shared D1 database (binding `DB`) is used by **both** the production and preview Workers. Feedback and the catalog live in it. Never apply an unreviewed migration to it.

- **feedback**: anonymous reactions and optional comments. No names, emails, or raw IPs. `ip_hash` is a salted rate-limit code and is cleared after 24 hours.
- **students**: pseudonym `code` (for example `S01`) and `consent_status` (`granted` / `denied` / `unknown`) plus an optional consent source. No real names.
- **classes**: slug, bilingual name, optional age band and schedule text.
- **works**: slug, student, class, bilingual titles/captions, asset path, sort order. Lab paintings are not rows in `works`.

`content/catalog.json` is canonical. `migrations/0001`–`0003` are applied. A later generated sync (`migrations/0004_catalog_sync.sql` on PR #2) is **not** applied until it is reviewed. `scripts/sync_catalog_d1.py` only writes SQL; it does not talk to D1.

## R2

R2 is being wired on PR #2. The intended layout is a **private** prefix for originals and a **public** prefix for the resized variants the site serves. Do not document or assume bucket names, bindings, or URLs that are still in motion. Until that work lands, published images may still ship in `site/assets/`. Originals and `*-source.jpg` files must never be served (the Worker 404s those paths). Stay on the R2 free tier; flag anything paid before enabling it.

## Consent model

`content/catalog.json` is the source of truth. `scripts/build_works.py` emits pages, tiles, images, and share cards only for students with `consent_status: granted`. The catalog API filters the same way, but hiding must not depend on JavaScript. Withdrawn consent also drops that student's lab remixes, character sheet, clip, and game if they are derived from that source. Home and WeChat share cards must be regenerated so they cannot keep a denied hero. After a consent change: rebuild the site, generate a D1 sync, and have the SQL reviewed before applying it to the shared database.

Current student and class assignments are placeholders (one code per portfolio work, class `unassigned`, plus extra codes for lab sources). Do not invent the real mapping.

## Tests and review

Every change after the initial scaffold goes on a **branch**. A **fresh adversarial review** happens before you open a PR. Do not merge without the captain's word.

Minimum checks:

```bash
python3 scripts/check_links.py
python3 scripts/build_works.py --pages-only && git diff --exit-code
python3 scripts/test_consent_build.py    # PR #2 branch
# Production dry-run (does not deploy):
python3 scripts/build_works.py --prod --pages-only
python3 scripts/check_links.py --prod
```

Reviewers should try to break consent (denied students still visible, including OG cards and lab derivatives), secret leakage, PII, and a preview-config build heading for production.
