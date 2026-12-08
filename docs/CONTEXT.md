# Project context

Living notes for agents starting with no chat history. Update this file as part of every task's definition of done, and copy the same three pack files to the box mirror at `/home/box/agent-data/projects/itsastudio/` when you change them. Do not put personal information in this file (no street addresses, no real names of children or family, no emails, no account IDs, tokens, or secret paths).

**`main` and PR #2 are not the same tree.** Follow `AGENTS.md` sections "State on main" and "After PR #2 merges". On `main`, `site.config.json` is production; there is no `site.config.prod.json`, and `--prod` is not implemented. Do not "fix" `site.config.json` on `main` to look like the PR #2 preview default.

## Goal and audience

Home Art Studio AI is a **Grok Builders application demo** for a real in-person kids' art studio, **It is a studio / 一个工作室**, in Bothell, WA. The audience is parents and reviewers of the demo: English and Chinese, mobile-first, and usable in WeChat. Ages 4–10 are the studio's core. The site is a concept demo, not a live product, and it must not invent usage numbers, results, or brands.

The demo shows a studio-first homepage, a pre-generated AI remix lab (no uploads), a shareable portfolio of student paintings shared with parent consent, classroom photos under the face rule, class info, WeChat contact, and an anonymous feedback widget.

## Current state

As of 2026-12-06 (America/Los_Angeles):

- **Production** (`main`, Worker `home-art-studio-ai`) serves the v9 site at https://itsastudio.org. On `main`, `site.config.json` is the production config (`https://itsastudio.org`, `NOINDEX` false). `www` and the production `workers.dev` host (`home-art-studio-ai.smartclaw.workers.dev`) 301 to the apex. The site is public. Preview hosts are not redirected.
- **Preview** (`preview.itsastudio.org`, Worker `home-art-studio-ai-preview`, also `home-art-studio-ai-preview.smartclaw.workers.dev`) is noindex and is the only place in-flight work should be deployed. A bare `npx wrangler deploy` updates **production** because `wrangler.jsonc` `"name"` is `home-art-studio-ai`. Preview has been deployed by targeting `home-art-studio-ai-preview` through the Cloudflare API via the Cloudflare MCP (see `AGENTS.md`).
- **PR #2** (`feat/r2-d1-mobile-wechat`) adds a D1 catalog (browse by placeholder student or class), build-time consent gating (including lab derivatives and home/WeChat share cards), mobile and WeChat polish (share card, font and performance choices, a WebGL fallback), `site.config.prod.json` plus `--prod` flags, and R2 hooks. It is deployed to preview only. A third adversarial review of that branch returned GO, then the captain enabled R2 and asked for the R2 migration to continue on that branch. **No merge and no production deploy until the captain's explicit word through Firstmate.**
- **R2** is enabled on the account as of 2026-12-06 and is being wired on PR #2 (private originals, public variants, so images can stop shipping in the repo). Treat bucket names and bindings as in motion. Stay on the free tier; flag anything paid first.
- **D1** is shared by production and preview. Feedback migrations `0001`–`0002` are in the `main` tree and applied. Catalog migration `0003` was applied to the shared database during PR #2 work, but the `0003` **file** lives only on PR #2, not on `main`. The generated `0004` catalog sync on PR #2 is **not** applied. On `main` the site build still reads `content/works.json` with no consent filter. Student and class mappings in the PR #2 catalog are placeholders.
- **CI** workflows sit in `ci/` and are not active (the GitHub token lacks the workflow scope; repo secrets for auto-deploy are not assumed to be set).
- A real WeChat official-account JS-SDK share was skipped (it needs an official account). Emulated mobile/WeChat screenshots exist; a real WeChat client test is still outstanding.
- The Cloudflare Web Analytics beacon is injected zone-wide. Turning it off would also affect production, so it waits on the captain.
- This context pack (AGENTS.md, this file, docs/HANDOFF.md) is the onboarding path for any agent, reviewer, or cloud agent. PR #3's first review was NO-GO for describing PR #2 config, consent, and catalog behavior as if they were already on `main`, and for omitting the production-Worker deploy warning; those are corrected in this file and `AGENTS.md`.

## Proposed homepage artwork feature

This branch is based on PR #2 at `53d2317` and does not change the shared preview or production deployment state.
The homepage hero uses the redacted original of **Calico cat on coral** from the existing lab media, while the painting stays in the lab and is not promoted to the portfolio or assigned to a class.
Its existing catalog consent controls the hero, original lab media, and AI derivatives; removing consent restores a different granted hero.
The home and WeChat share cards regenerate with the selected hero; any preview deployment must publish the updated cards on preview and verify both image types.
No shared D1 writes, R2 configuration changes, or new child identifiers are needed.
Use the preview Worker only, and do not schedule a production deploy or merge without explicit owner approval.

## Decision log

Dates are in America/Los_Angeles.

- **2026-12-06 — Domain.** The public site uses `itsastudio.org`. `www.itsastudio.org` and `home-art-studio-ai.smartclaw.workers.dev` 301 to the apex (same path and query). Preview hosts stay on `preview.itsastudio.org` / `home-art-studio-ai-preview.smartclaw.workers.dev` and are noindex, so in-flight work is not indexed and is not confused with production.
- **2026-12-06 — Face rule.** The original "no children's faces" rule was replaced by the captain: side and profile faces stay unmasked; only frontal faces get a light soft blur. Parent consent to display the classroom photos was given. Photos that show a house exterior or other residential details are not used. Raw photos are never committed.
- **2026-12-06 — Repo stays public.** The captain's word is to keep the repository public and not to change visibility. A draft GitHub Support request to clear historical git objects may be shown to the captain; **never submit the GitHub Support purge request** without a later explicit word.
- **2026-12-06 — R2 and D1.** The captain asked to use the proposed storage plan (R2 for media, D1 for a browsable catalog) and to make the site mobile-friendly with a good WeChat experience. R2 could not be created that day (product not yet enabled on the account), so PR #2 shipped D1 catalog tables, consent filtering, and mobile/WeChat work with images still in the repo, plus hooks for a later private bucket. Production and preview share one D1 database, so catalog syncs need review before apply.
- **2026-12-06 — Consent leaks found and fixed on PR #2.** Reviewers found that a denied student could still appear on home and WeChat share cards under `--pages-only`, that lab remixes, the character sheet, the clip, and the game were not gated on the source student's consent, and that full-resolution source files were publishable. Fixes: always regenerate those share cards, gate lab derivatives on the source's consent, move sources to `content/sources/`, and have the Worker 404 `*-source.jpg`. A later review returned GO on those fixes. Those behaviors exist on PR #2 only; `main` still builds from `works.json` with no consent filter.
- **2026-12-06 — R2 enabled.** The captain confirmed R2 is enabled. The migration (private originals, public variants, stop shipping images in the repo) continues on PR #2, preview only.
- **2026-12-06 — Context pack (PR #3) corrected.** The first review of this pack was NO-GO: it described the PR #2 preview-default `site.config.json`, `--prod` flags, catalog.json, consent-filtered builds, catalog APIs, and source 404s as if they were already on `main`, and it did not warn that a bare `npx wrangler deploy` updates the production Worker. The pack now splits "State on main" from "After PR #2 merges."

## Open decisions (waiting on the captain)

1. **Student and class mapping.** Placeholder codes (one per portfolio work, class `unassigned`, plus codes for lab sources) must not be replaced with a guessed grouping.
2. **Zone-wide analytics beacon.** Disabling Cloudflare Web Analytics / RUM is a zone setting and would affect production. Leave it until the captain decides.
3. **Real WeChat test.** A test on a real WeChat client (not only an emulated UA) is still needed.
4. **PR #2 merge and production deploy.** Not until explicit word through Firstmate. After that merge, the sequence is in `AGENTS.md` (`build_works.py --prod`, `check_links.py --prod`, commit, merge, deploy production, verify). Applying the 0004 D1 sync also needs review because D1 is shared. `--prod` does not exist on `main` today.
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

## URLs

- Production: https://itsastudio.org
- Preview (noindex): https://preview.itsastudio.org
- Preview workers.dev host: https://home-art-studio-ai-preview.smartclaw.workers.dev
- Repo: https://github.com/huwangtao123/home-art-studio-ai
- PR #1 (merged): https://github.com/huwangtao123/home-art-studio-ai/pull/1
- PR #2 (open, preview only): https://github.com/huwangtao123/home-art-studio-ai/pull/2
- This context-pack PR: https://github.com/huwangtao123/home-art-studio-ai/pull/3

### Preview share-card isolation candidate

- The noindex preview build produces revision-specific home and WeChat share URLs. The generated module and its path manifest are ignored build artifacts under `preview-share-worker/`, not part of static Assets or shared R2. The preview build neither uploads nor writes the legacy R2 share keys. Production build routing is unchanged.
- On preview, the Worker must check the current D1 grant for **every** contributor on each GET or HEAD. A missing grant, failed query, or stale URL fails closed; the legacy preview URLs are not served by this candidate. Cache-control prevents new browser/CDN caching, but cannot retract copies already cached by outside platforms. Do not roll back to a module that can serve the legacy ungated collage: first establish an independently reviewed content-free fallback Worker release for rollback and verify legacy preview-cache invalidation (do not purge the live site).
- Build and test: `python3 scripts/build_works.py --pages-only`, `python3 scripts/check_links.py`, `python3 scripts/test_consent_build.py`, `node scripts/test_worker_media.mjs`, and `node scripts/test_preview_share.mjs`. For local routing verification, use the compiled module with mocked bindings. The default-branch Actions candidate deliberately rejects Worker changes and cannot publish this module; a separately reviewed preview-only upgrade path that verifies the build artifact, binding inventory and rollback is required. Build the module and HTML together; image hashes depend on the Noto CJK, Pillow, and JPEG encoder versions. Verify that the reviewed paths and module agree before upload. No production, Cloudflare, shared media, or D1 changes are part of this branch.

## 2026-12-08: Preview restored after the first share-card upgrade

- After the first restoration, live preview and its workers.dev alias served the reviewed preview commit `4a07118` (Cloudflare version `268246ce`). The first protected publish run staged both versions but stopped after it could not immediately confirm the maintenance response; the safe maintenance version `2362eb48` was later confirmed on both hosts. The owner expressly authorized a one-time promotion of the already-staged candidate, without re-uploading or touching production.
- After promotion, both hosts returned the reviewed homepage with **Calico cat on coral** as the lead image, both revisioned share JPEGs returned `no-store` and `noindex`, and all checked legacy variants returned `404` with `no-store`. The production homepage fingerprint matched before and after. Still to do: verify a real WeChat in-app browser.
- **Do not rerun the initial-upgrade publish job now.** Its baseline is the pre-upgrade site. A future workflow PR must replace that one-time baseline and retain the consent checks, the preview-only scope, and an explicit owner release gate. Draft PR #12 is only the checkout runtime upgrade; it is not that release-workflow change.

## 2026-12-08: First rolling preview release

- [Actions run 48175527937](https://github.com/huwangtao123/home-art-studio-ai/actions/runs/48175527937) passed the GitHub build and published the exact unmerged `ad06675f` from PR #14 to both preview hosts as Worker version `e6444ea7`. The contact block explains same-phone WeChat QR options and links to the unchanged full-size QR. The release verified HTML, CSS, QR bytes, consent-gated share images, and legacy route rejection. Real WeChat client testing is still outstanding.
- #15 added the repeated static preview release path, and #16 authenticated the read-only PR metadata check. The obsolete first-upgrade workflow is disabled. Keep studio-preview approval in effect until the set of applications able to modify main and its trusted release code is safely isolated. No production deploy or Cloudflare binding, audience or data changes were made.

## 2026-12-08: Sketchbook homepage and clay-film game live on preview

- Preview hosts now serve PR #17 commit `03fca511` (Worker version `bf8975d2`). [Actions run 48178882780](https://github.com/huwangtao123/home-art-studio-ai/actions/runs/48178882780) passed build and deployment. The homepage now uses the v0.2 gallery treatment and bilingual sketchbook challenge, places existing course cards before classroom photos, and preserves the QR contact improvement. The consent-gated hero, student media and share-card payload were unchanged. No public originals, new student data or third-party design uploads.
- `/game/` now serves the fictional clay-film game on preview. A real desktop-browser playthrough completed; browser tests at 320, 390 and 1280 px covered alternate story branches, language, reduced motion and return to the studio. A second test covered automatic playback, and independent HTTPS byte checks verified home/game scripts/styles and QR on both hosts. Native WeChat is still untested.
- Only release tooling #18 was merged. #17 is open and unmerged; production-normalized homepage bytes still match the prior baseline, and production has not been deployed. The prior preview build `e6444ea7` remains the tested rollback for this release. The new release is the noindex baseline for the next rehearsed deployment; keep owner preview approval and Friday production planning separate.
