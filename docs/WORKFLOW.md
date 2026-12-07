# It is a studio: gstack release playbook

Use this workflow for the Bothell studio website. It adapts [gstack’s sprint](https://github.com/garrytan/gstack) to the studio’s existing [task handoff](https://github.com/huwangtao123/home-art-studio-ai/blob/docs/agent-context/docs/HANDOFF.md). It does not install gstack, add CI, or authorize a deployment.

## Pick the right path

- **Small, reversible change:** one handoff, a short test plan, a separate branch, current-head review, and a preview check. Do not turn a hero swap into a full product offsite.
- **Changes to navigation, consent, storage, or deployment:** use the full workflow. State the failure and rollback paths before implementation.
- **First parent task to protect:** on a phone, a parent can find a class, see consented student work, and reach the studio on WeChat in English or Chinese. The AI lab does not have to be opened for any of those steps.

## From idea to rollout

| Stage | What we do | Evidence to carry forward |
| --- | --- | --- |
| Discover: `/office-hours` or `/plan-ceo-review` | Record the parent problem and one observed example. Say what is out of scope. Skip this ceremony for straightforward owner requests. | A short task brief with the desired result and what will not change. |
| Plan: `/plan-eng-review`; `/plan-design-review` for UI | List affected routes, asset and consent paths, branch, and affected environments. Decide what to measure before changing the code. | A small test matrix with paths, expected behavior, data impact, and rollback. |
| Build and review: `/review` | Make one coherent change on a branch. Review the latest commit, not an earlier PR revision. | Exact SHA, review result, resolved findings, and relevant automated tests. |
| QA: `/qa-only` first | Check desktop, mobile (375 and 390 px), and both languages. Test contact, class and student routes, consent withdrawal, and the image fallback when they are affected. | Actual vs. expected, screenshot if appropriate, and a clear label: real WeChat device or simulated user agent. |
| Open the PR: `/gstack-ship` | Include the change, checks, screenshot or authorized link if useful, deployment state, and one clear reviewer decision. | PR link and the reviewed commit. A merged branch is not a deployed site. |
| Release: split `/land-and-deploy` | Upload and deploy only the preview Worker first. Verify live preview, then ask the owner about main/production separately. | Verified preview URL, commit and Worker version; explicit production approval later. |
| Learn: `/canary`, `/document-release`, `/retro` | Check the approved routes after release, update `docs/CONTEXT.md`, and add only new, reproducible problems to the next task list. | Release receipt and one next action. Do not schedule a standing check until the owner chooses a cadence. |

## Stop/go gates

**Preview GO:** the built canonical host is `https://preview.itsastudio.org`, pages are noindex, the destination is exactly `home-art-studio-ai-preview`, and the rollback Worker version is known. Before any media write, verify there is no effect on production or confirm preview-only storage. Do not write shared D1 or overwrite shared R2 keys just to make a preview match.

**Production GO:** the owner approves the specific tested revision. Verify the production asset bindings first, rebuild with the production branch’s documented configuration, and check production canonical URLs are indexable. Do not reuse the preview build. Production and preview currently share D1, and the branches describe shared R2 media; a Worker rollback does not roll back shared database or bucket changes. No unreviewed data migration is part of a site deploy.

**Privacy GO:** denied, unknown, or missing consent means no rendered work, public media, thumbnails, AI derivatives, or share cards for that source. Keep names and signatures out, raw originals private, frontal faces softly blurred, side profiles unchanged, and label AI remixes. Verify both positive and negative cases. Browser QA must not publish a student image to a new audience or call third-party analytics just to measure a task.

## What the Calico change exposed

- [PR #4](https://github.com/huwangtao123/home-art-studio-ai/pull/4) was reviewed and merged to the preview development branch. It passed the preview-config build, link checks, consent withdrawal, desktop and mobile checks, and simulated WeChat with JPEG fallback. That does not establish that Cloudflare is serving the commit, or that a real WeChat device passed.
- The preview Worker’s deployment list shows manual API releases, not an attached Git build. The existing `ci/deploy.yml` is parked outside `.github/workflows/`; it runs bare Wrangler deploy on `main`. **Do not activate it as written.**
- The new hero reuses a consented redacted variant already served by preview, but the homepage and WeChat thumbnails are regenerated assets. Those separate objects need preview-safe publication and verification. Dashboard login by itself is not an authenticated static-asset upload.

## Improvement order

1. **First: one manual, preview-only release path.** Pin a branch/commit, build from a clean tree, validate target Worker, canonical and noindex, save the asset list and rollback version, upload using approved deploy access, then record the live result. Use explicit preview-scoped media keys or storage before updating thumbnails; do not bundle that with a production migration.
2. **Next: PR checks with no deployment credentials.** Promote build, link, and consent tests to a read-only check, with reproducible redacted fixtures, a separate job for mobile routes, and screenshots kept within the approved audience. Before adding deploy CI, make a separately reviewed, manually triggered preview job with a fixed target and restricted credentials.
3. **Then: real WeChat smoke and a small canary.** A studio owner or approved reviewer opens the preview in WeChat and checks the class route, the visible share thumbnail, and contact. Automate read-only checks for broken core routes, canonical/noindex, and missing public images; report only new failures. Decide event-driven versus weekly checks separately.

### Release receipt

Record: task and parent outcome; PR and reviewed SHA; intended and actual Worker/version; canonical and noindex; relevant desktop, mobile and WeChat evidence; consent test; cloud asset changes; rollback version; next owner decision. If login, authorization, isolation, or deploy verification is missing, report the blocker and do not call the release shipped.
