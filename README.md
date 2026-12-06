# Home Art Studio AI

A demo for an in-person kids' art studio (ages 4–10): **a child's painting becomes a character that comes back every week.**

Built as a demo for a Grok Builders application. It is a concept demo, not a live product, and it claims no usage numbers or results.

## What the demo shows

1. **This week's painting**: a class painting (cropped, no name or signature).
2. **Character sheet**: "Peek", an invented character based on the painting.
3. **Three styles** for the same painting: gouache picture-book, risograph print, clay stop-motion.
4. **A short clip** (about 8 s) animated from the gouache version.
5. **Next week**: a second painting (a bedroom with red bows) in the same three styles, to show the story continuing.
6. **How it helps the studio**: enrollment promotion, weekly retention, end-of-term re-creation.
7. **About the studio**: facts taken from the studio's public site repo, <https://github.com/huwangtao123/bothellstudio>.

## AI labeling and privacy rules

- Every AI image and clip carries the visible line **"AI remix of a student painting"**, burned into the file and repeated in its caption on the page.
- AI output is never presented as the child's own work. Original paintings sit in their own marked blocks, separate from AI output (`site/assets/originals/` vs `site/assets/ai/`).
- Paintings are shown with parent consent and cropped so no child's name, signature, or date appears. Only the redacted copies are in this repo; the raw photos are not.
- No children's faces and no real people in any image or clip.
- No child's voice is used or cloned. The demo clip has no voice line.
- The character name "Peek" is invented. It is never a student's name.
- AI images and the clip were made with Grok Imagine, using the redacted paintings as references.

## Run locally

No build step. Open `site/index.html`, or:

```bash
python3 -m http.server --directory site 8000
# http://localhost:8000
```

All paths are relative, so the site works from any URL path.

## Checks and deploy

Hosted on **Cloudflare Workers with static assets**: `wrangler.jsonc` serves `./site`, and `src/worker.js` handles requests first (`/api/*` returns 404 JSON for now, reserved for future routes) and passes everything else to the static assets.

- `ci/check.yml` (to be moved to `.github/workflows/check.yml`) runs `scripts/check_links.py`, which fails if `site/index.html` references a missing local file or uses an absolute path.
- `ci/deploy.yml` (to be moved to `.github/workflows/deploy.yml`) runs `wrangler deploy` on push to `main`. It needs two repository secrets: `CLOUDFLARE_API_TOKEN` (Workers Scripts: Edit) and `CLOUDFLARE_ACCOUNT_ID`.
- The workflow files sit in `ci/` for now because the token used for the first push could not create workflows. Move them into `.github/workflows/` to turn them on.
- Manual deploy: `npx wrangler deploy` (after `npx wrangler login`).
- Local preview with the worker: `npx wrangler dev`.

## Layout

```
site/            static site (index.html, style.css, assets/)
src/worker.js    Worker entry (static assets + /api placeholder)
wrangler.jsonc   Cloudflare config
scripts/         link check
ci/              GitHub Actions workflows (check, deploy), not yet active
```
