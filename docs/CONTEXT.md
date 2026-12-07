# Project context

Living notes for agents starting with no chat history. Update this file as part of every task's definition of done, and copy the same three pack files to the box mirror at `/home/box/agent-data/projects/itsastudio/` when you change them. Do not put personal information in this file (no street addresses, no real names of children or family, no emails, no account IDs, tokens, or secret paths).

**`main` and PR #2 are not the same tree.** Follow `AGENTS.md` sections "State on main" and "After PR #2 merges". On `main`, `site.config.json` is production; there is no `site.config.prod.json`, and `--prod` is not implemented. Do not "fix" `site.config.json` on `main` to look like the PR #2 preview default.

## Goal and audience

Home Art Studio AI is a **Grok Builders application demo** for a real in-person kids' art studio, **It is a studio / 一个工作室**, in Bothell, WA. The audience is parents and reviewers of the demo: English and Chinese, mobile-first, and usable in WeChat. Ages 4–10 are the studio's core. The site is a concept demo, not a live product, and it must not invent usage numbers, results, or brands.

The demo shows a studio-first homepage, a pre-generated AI remix lab (no uploads), a shareable portfolio of student paintings shared with parent consent, classroom photos under the face rule, class info, WeChat contact, and an anonymous feedback widget.

## Current state

As of 2026-12-06 (America/Los_Angeles):

- **Production** (`main`, Worker `home-art-studio-ai`) serves the v9 site at https://itsastudio.org. On `main`, `site.config.json` is the production config (`https://itsastudio.org`, `NOINDEX` false). Photos still ship in `site/assets/`. `www` and the production `workers.dev` host (`home-art-studio-ai.smartclaw.workers.dev`) 301 to the apex. The site is public. Preview hosts are not redirected. Production has no `MEDIA` binding yet.
- **Preview** (`preview.itsastudio.org`, Worker `home-art-studio-ai-preview`, also `home-art-studio-ai-preview.smartclaw.workers.dev`) is noindex and is the only place in-flight work should be deployed. A bare `npx wrangler deploy` updates **production** because `wrangler.jsonc` `"name"` is `home-art-studio-ai`. Preview deploys come from the PR #2 branch via the Cloudflare API through the Cloudflare MCP (see `AGENTS.md`). Do not use Wrangler to deploy preview; that can drop the API-attached `MEDIA` binding.
- **PR #2** (`feat/r2-d1-mobile-wechat`, R2 migration landed at `53d2317`) adds a D1 catalog (browse by placeholder student or class), build-time consent gating (including lab derivatives and home/WeChat share cards), mobile and WeChat polish, `site.config.prod.json` plus `--prod` flags, and private R2 buckets with Worker-gated `/media/` on the preview Worker. It is deployed to preview only. **No merge and no production deploy until the captain's explicit word through Firstmate.**
- **R2** is enabled and live on the preview Worker. Two private buckets, no r2.dev and no custom domain: `home-art-studio-variants` is served only at `/media/<key>` (binding `MEDIA` on the preview Worker only, consent-gated per request through `_index.json` plus D1, failing closed); `home-art-studio-originals` is unbound and never served. On that branch, `site/` has no tracked photos. Never add `r2_buckets` to `wrangler.jsonc`. Stay on the free tier; flag anything paid first.
- **D1** is shared by production and preview. Feedback migrations `0001`–`0002` are in the `main` tree and applied. Catalog migration `0003` was applied to the shared database during PR #2 work, but the `0003` **file** lives only on PR #2, not on `main`. S10 and S11 rows were added additively to the shared D1. The generated `0004` catalog sync on PR #2 is **not** applied in full. On `main` the site build still reads `content/works.json` with no consent filter. Student and class mappings in the PR #2 catalog are placeholders.
- **CI** workflows sit in `ci/` and are not active (the GitHub token lacks the workflow scope; repo secrets for auto-deploy are not assumed to be set).
- A real WeChat official-account JS-SDK share was skipped (it needs an official account). Emulated mobile/WeChat screenshots exist; a real WeChat client test is still outstanding.
- The Cloudflare Web Analytics beacon is injected zone-wide. Turning it off would also affect production, so it waits on the captain.
- This context pack (AGENTS.md, this file, docs/HANDOFF.md) is the onboarding path for any agent, reviewer, or cloud agent. PR #3's first review was NO-GO for describing PR #2 config as if it were already on `main`; a second review required this pack to match the landed R2 layout on PR #2 at `53d2317`.

## Decision log

Dates are in America/Los_Angeles.

- **2026-12-06 — Domain.** The public site uses `itsastudio.org`. `www.itsastudio.org` and `home-art-studio-ai.smartclaw.workers.dev` 301 to the apex (same path and query). Preview hosts stay on `preview.itsastudio.org` / `home-art-studio-ai-preview.smartclaw.workers.dev` and are noindex, so in-flight work is not indexed and is not confused with production.
- **2026-12-06 — Face rule.** The original "no children's faces" rule was replaced by the captain: side and profile faces stay unmasked; only frontal faces get a light soft blur. Parent consent to display the classroom photos was given. Photos that show a house exterior or other residential details are not used. Raw photos are never committed.
- **2026-12-06 — Repo stays public.** The captain's word is to keep the repository public and not to change visibility. A draft GitHub Support request to clear historical git objects may be shown to the captain; **never submit the GitHub Support purge request** without a later explicit word.
- **2026-12-06 — R2 and D1 (plan).** The captain asked to use the proposed storage plan (R2 for media, D1 for a browsable catalog) and to make the site mobile-friendly with a good WeChat experience. R2 could not be created that day (product not yet enabled on the account), so PR #2 first shipped D1 catalog tables, consent filtering, and mobile/WeChat work with images still in the repo. Production and preview share one D1 database, so catalog syncs need review before apply.
- **2026-12-06 — Consent leaks found and fixed on PR #2.** Reviewers found that a denied student could still appear on home and WeChat share cards under `--pages-only`, that lab remixes, the character sheet, the clip, and the game were not gated on the source student's consent, and that full-resolution source files were publishable. Fixes: always regenerate those share cards, gate lab derivatives on the source's consent, move sources to `content/sources/`, and have the Worker 404 `*-source.jpg`. A later review returned GO on those fixes. Those behaviors exist on PR #2 only; `main` still builds from `works.json` with no consent filter.
- **2026-12-06 — R2 enabled; private buckets with Worker-gated serving.** The captain enabled R2. The migration landed on PR #2 (`53d2317`): two private buckets, no r2.dev and no custom domain, with variants served only through the preview Worker at `/media/<key>` and consent-gated per request (`_index.json` plus D1, failing closed). The Worker binding was chosen because an r2.dev URL would bypass the consent check. Originals are in an unbound bucket and never served. Tracked photos were removed from `site/` on that branch. S10 and S11 rows were added additively to the shared D1 so the lab-source paintings have a consent flag. Production still has no `MEDIA` binding.
- **2026-12-06 — Context pack (PR #3) corrected.** The first review of this pack was NO-GO: it described PR #2 config and consent behavior as if they were already on `main`, and it did not warn that a bare `npx wrangler deploy` updates the production Worker. A second review required the pack to describe the landed R2 layout instead of "being wired."

## Open decisions (waiting on the captain)

1. **Student and class mapping.** Placeholder codes (one per portfolio work, class `unassigned`, plus S10/S11 for lab sources) must not be replaced with a guessed grouping.
2. **Zone-wide analytics beacon.** Disabling Cloudflare Web Analytics / RUM is a zone setting and would affect production. Leave it until the captain decides.
3. **Real WeChat test.** A test on a real WeChat client (not only an emulated UA) is still needed.
4. **PR #2 merge and production deploy.** Not until explicit word through Firstmate. After that word, follow the README merge checklist in `AGENTS.md`: `--prod` build and check, commit, bind `MEDIA` on the production Worker, upload, `verify_media_live.py` against production, merge, deploy the production-config build. Applying the 0004 D1 sync also needs review because D1 is shared. `--prod` does not exist on `main` today.
5. **GitHub history-purge request.** A draft may be shown to the captain. Never submit the GitHub Support purge request, and do not change repo visibility.

## Known follow-ups

For a later branch, not sneak-ins on a merge:

- When a lab or game source student is denied, leftover game JS, CSS, and i18n may remain; a denied build must not delete tracked binaries by accident.
- Fail the build when a lab catalog row is missing (portfolio works already fail closed).
- Spell out in-repo that a consent change needs a rebuild plus a reviewed D1 sync.
- 404 responses for missing assets sometimes carry an image MIME type.
- Copy and content leftovers from earlier review: footer "demo" wording, the "11+" age line, the summer camp line, blur wording, game title i18n, cropped sprites, dates written on paintings, `robots.txt` and a sitemap.
- Auto-deploy CI needs the GitHub `workflow` scope and repo secrets before `ci/*.yml` can move to `.github/workflows/`.
- An optional weekly feedback-summary routine remains unconfirmed.
- `upload_r2_media.py --apply` and `--pull` need a token and are untested; prefer `--emit` for MCP uploads until they are proven.

## URLs

- Production: https://itsastudio.org
- Preview (noindex): https://preview.itsastudio.org
- Preview workers.dev host: https://home-art-studio-ai-preview.smartclaw.workers.dev
- Repo: https://github.com/huwangtao123/home-art-studio-ai
- PR #1 (merged): https://github.com/huwangtao123/home-art-studio-ai/pull/1
- PR #2 (open, preview only): https://github.com/huwangtao123/home-art-studio-ai/pull/2
- This context-pack PR: https://github.com/huwangtao123/home-art-studio-ai/pull/3
