# Task handoff

Use this template for every factory task on Home Art Studio AI / itsastudio.org so a new agent can start without the prior chat. Copy the brief into the task prompt. Keep the public files free of personal information (no street addresses, no real names of children or family, no emails, no account IDs, tokens, or secret paths). Refer to people by role (captain, studio owner, Firstmate).

A box-local mirror of `AGENTS.md`, `docs/CONTEXT.md`, and this file is kept at `/home/box/agent-data/projects/itsastudio/` for agents that cannot clone the repo. If you change the pack in git, update the mirror too.

## Task brief template

```md
# Task <FACTORY-ID>

- Task id:
- Goal: (one or two sentences)
- Captain's verbatim word: (quote, or "none yet")
- Scope in:
- Scope out:
- Files / paths:
- Branch: (new branch from the agreed base; never commit straight to main after the initial scaffold)
- Preview / prod gate: (branch-dependent — read AGENTS.md "State on main" vs "After PR #2 merges". Never "fix" site.config.json on main to match PR #2 or these bullets.)
  - On main: site.config.json is already production (https://itsastudio.org, NOINDEX false). There is no site.config.prod.json. build_works.py and check_links.py ignore --prod. Do not hand-edit site.config.json to a preview URL on main.
  - Preview: deploy only from the PR #2 branch, to Worker home-art-studio-ai-preview (https://preview.itsastudio.org and home-art-studio-ai-preview.smartclaw.workers.dev), via the Cloudflare API / MCP. Never run a bare `npx wrangler deploy` — wrangler.jsonc "name" is the production Worker. Do not use Wrangler (including a --name override) to deploy preview; that can drop the API-attached MEDIA binding. Do not invent a second wrangler config.
  - After PR #2 merges: site.config.json is the preview config; production values live in site.config.prod.json; pass --prod to build_works.py and check_links.py. Do not hand-edit the config files to switch hosts, and do not deploy a preview-config build to production.
  - Production: only after the captain's word through Firstmate. After PR #2: follow the README merge checklist in AGENTS.md (build_works.py --prod, check_links.py --prod, commit, bind MEDIA on the production Worker, upload, verify_media_live.py against production, merge, deploy Worker home-art-studio-ai). On main today, the committed tree is already a production-URL build and photos still ship in site/assets/.
- Acceptance checks:
  - [ ] Commands and tests in AGENTS.md pass for the branch you are on (include the consent test only when the branch has it).
  - [ ] Hard rules in AGENTS.md still hold (names/signatures, face rule, AI label, consent, no invented numbers or brands, no secrets, no GitHub Support purge submission).
  - [ ] Fresh adversarial review completed before the PR is opened.
  - [ ] docs/CONTEXT.md updated (current state, decision log, open decisions, URLs).
  - [ ] Box mirror refreshed if the pack files changed.
- Refuse if out of scope: anything that is not Home Art Studio AI / itsastudio.org, or that would merge, deploy production, change visibility, delete the repo, post to X, submit an application, enable a paid feature without flagging it, enable r2.dev / a public bucket / a custom domain on the media buckets, add r2_buckets to wrangler.jsonc, or submit the GitHub purge request, without the captain's explicit word relayed by Firstmate.
- Definition of done: the acceptance checks above, a PR (not merged) or a written blocker, a report against this task id to Firstmate, and CONTEXT.md updated.
```

## Who owns what

| Role | Owns |
| --- | --- |
| Firstmate | Orchestration. Assigns factory task ids, relays the captain's verbatim words, and holds questions for the captain. Crewmates report against the task id, not to the captain. |
| Art Studio Desk | The site, the public repo, demo assets (including generating approved image and clip variants), Cloudflare Workers deploys, D1/R2 work, and this context pack. Executes video concepts once they are written. |
| Video Ideation Desk | Video concepts and storyboards only. Art Studio Desk executes them. |
| Reviewers | Fresh adversarial agents, one review per change, before a PR is opened. They do not merge. |
| Captain | Approves merges, production deploys, visibility changes, repo deletion, paid features, and any GitHub Support submission. Only the captain's verbatim word relayed by Firstmate counts. |

## Working agreements

- Charter fit: refuse work outside Home Art Studio AI / itsastudio.org and say so.
- After the initial scaffold, every change goes on a branch. Do not open a PR until a fresh adversarial review has run.
- Cloud agents are not available on this plan. Build and push from the shared computer when the captain has approved that path for this project. Use a separate git worktree when another worker already has the main checkout.
- Stay on the free tier. Flag anything paid before enabling it.
- Keep usage low. Never print or commit secrets.
- Questions for the captain go through Firstmate, with no widgets in that relay.
- Never run a bare `npx wrangler deploy`.
