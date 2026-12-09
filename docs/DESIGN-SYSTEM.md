# It is a studio — Design system

**Status:** Proposed v0.2, December 2026. Reference implementation: [preview development branch](https://github.com/huwangtao123/home-art-studio-ai/tree/feat/r2-d1-mobile-wechat) at `ad06675`. This change applies the warm gallery theme to the homepage only; no change to asset permissions, contact behavior or deployment. “Current” describes audited code; “standard” describes the target for subsequent PRs.

## v0.2 application

[Design reference tokens](design-system/tokens.css) document the light gallery and dark play/lab roles. The existing stylesheet applies only the homepage subset under `.studio-home.studio-system`; there is no new runtime stylesheet or shared route dependency. Keep the matching role values in sync when updating that subset. The palette adds three quiet tints for the existing course age cards; labels, never hue, identify them.

On home, use a restrained paper grain behind the existing consented foreground artwork and portfolio frames, with solid paper under captions. The classroom section starts with the current learning promise and the three existing course cards, then shows the already-approved classroom photos as context. Keep the original folio captions, the catalog's filter controls, the original/AI distinction, and the WeChat CTA and same-phone instructions. Do not imply age groups are developmental ranks or add unverified promises, curriculum, times, prices, or artwork.

**Game/stepper:** In the play/lab theme, the order, name, and status of each step remain visible at narrow widths. Use `aria-current="step"` and text for current state; use native buttons for actions, status text for feedback, optional sound, reduced motion, and a non-drag/keyboard equivalent. Never add real student art until permissions and derived-media labels have been independently checked.

## 1. Design direction: a quiet gallery for families

Use warm paper, strong ink, generous margins, and a real student painting as the visual anchor. Labels should read like gallery captions, not product badges. The navy AI lab is a separate room, not a new personality for the main site. Keep portfolio, classes and WeChat contact reachable from the homepage without using the lab. Show the bilingual studio name clearly. Avoid a carousel or motion as the only route to important information.

Hierarchy: **student artwork → what the studio offers → what to do next**. Keep one filled primary action per section; use a text or outline link for alternatives. Use specific words, e.g. “Ask about classes on WeChat / 微信咨询课程,” not “Get started.” Show age ranges, schedules, availability, and claims only when sourced and approved.

## 2. Foundations

### Color and use

Current values come from [`site/style.css`](https://github.com/huwangtao123/home-art-studio-ai/blob/d72edd70cff8cfc37b1361d0a3461b54cdf95f71/site/style.css). Ratios are calculated for the solid colors, not for blended backgrounds or whole components.

| Role | Current value | Standard |
| --- | --- | --- |
| Paper / ink | `--paper #f3eee4` / `--ink #1a1612` | Main surfaces, body text and filled primary actions; **15.56:1**. |
| Quiet text | `--mute #6a645c` | Captions/secondary text on paper; **5.06:1**. Avoid further opacity reduction on readable text. |
| Link / light focus | `--accent #1557d4` | Links and visible focus on paper; **5.43:1**. Keep in-paragraph links underlined; do not rely on color. |
| Original artwork | `--orig #0f6e62` | Original/consent credit or status icon **with text**; **5.30:1** on paper. |
| Decorative rule | `--rule #d9d1c4` | Separators only if no state or edge depends on them; **1.31:1** on paper. |
| Lab surface/text | `#14204a` / `#fbf6ea` | Scope to the AI lab; **14.58:1**. |
| Lab action/focus | `#ffd166` on `#14204a` | Lab-only emphasis; **10.91:1**. |
| Input boundary (proposed) | `--border-control: #6a645c` | Use where an input or control edge must be visible. Today feedback fields use the light decorative rule on white. |

Require [WCAG 2.2 AA](https://www.w3.org/TR/WCAG22/): 4.5:1 for normal text, 3:1 for large text and essential control boundaries/states, measured against the actual adjacent color. Typography, outlines, icons and explicit labels carry meaning without color.

### Type and space

- **Current:** serif headings (Iowan Old Style → Palatino/Georgia), system sans body (Avenir Next → Segoe UI → Helvetica Neue → system UI), 18px base / 1.55 line height, fluid display sizes. No remote fonts. Existing mobile homepage title is `clamp(1.7rem, 8vw, 2.5rem)`.
- **Standard:** keep Latin display serif and alternate to a device CJK stack under Chinese language, e.g. `"PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Noto Sans CJK SC", system-ui, sans-serif`. These are local fallbacks, not downloads. Give Chinese display text ~1.18–1.25 line height, no forced uppercase or added tracking, and allow CJK wrapping at narrow widths. Keep readable navigation and captions (aim 14px+); inputs at least 16px. Keep interactive CTA footprints at least **44 × 44 CSS px** as the studio target (primary buttons preferably 48px high).
- **Proposed shared spacing:** 4, 8, 12, 16, 24, 32, 48, 64px; use 16–20px mobile gutters, and use existing 1100–1240px desktop containers before inventing a new wrapper. Radius: 6–8px for images/small controls, 12–14px for panels, pills for selection. Keep frames flat or use one quiet shadow. Consolidate repeated values gradually rather than changing every page in one PR.
- **Responsive:** homepage stacks with artwork first below 900px, then pairs text/art. Current portfolio is two columns, three from 980px. For card-heavy variants, keep two only while captions/actions wrap naturally; allow a single column at 320px or with zoom/long labels. Do not use global overflow hiding as proof of reflow. Check the sticky header does not hide anchor destinations or keyboard focus.

## 3. Component contracts

| Component | Current hooks | Standard and states |
| --- | --- | --- |
| Header + language | `.mast`, `.lang-toggle`, `.skip` | Bilingual destinations are discoverable; preserve page/filters on switch and update `lang`, accessible labels and status copy. Visible focus, current-page indicator and functional skip link. An older WebView gets opaque paper when translucent chrome is unsupported. |
| Hero + CTA | `.mhero`, `.mhero-art`, `.btn-solid`, `.btn-text` | Use a consented redacted variant, meaningful EN/ZH alt and a caption. Do not crop the student work to fit a marketing ratio. Keep the WeChat action visible and keyboard-reachable; lazy-load below-fold art, not the visible hero. |
| Portfolio card | `.work-tile`, `.tile-meta`, `.tile-title` | Stable aspect slot and intrinsic width/height; contain entire artwork. Title and thumbnail identify the same target. Bilingual title, optional story tags, and original/AI credit; a load failure gets a neutral text fallback, never a raw URL or an unapproved work. |
| Filter/chip | `.filter-row`, `.filter-chip`, `.filter-link`, `.catalog-status` | Native button + `aria-pressed` for in-place filters; actual links + `aria-current` for navigation. Selected state uses filled ink plus programmatic state, with separate high-contrast keyboard focus. Native reset / “Show all”; announce count or empty result politely. Retain all allowed content if enhancement is unavailable. |
| Story role (proposed) | Reuse filter/chip and card patterns | **Character / 角色**, **Environment / 场景**, **Story / 剧情**. Keep roles different from class/student and source provenance; no implied author identity, film release consent, or invented classifications. An untagged work stays browsable. Final labels/combination behavior follow the accepted taxonomy work. |
| Lab comparison | `.ailab`, `.lab-style`, `.compare-range` | Text labels for original and AI remix never disappear on hover or mobile. Native range supports keyboard; also provide a non-drag route to show each view. Test both ends, focus, no-WebGL, reduced motion and playback errors. No autoplay requirement. |
| Contact/share | `.enroll`, `.share-btn`, `.wechat-save-hint` | Keep direct contact text and approved QR available together. On the same phone, explain the platform-appropriate long-press or screenshot-to-scan route; do not require scanning another screen. Share/copy uses the current host and gives a status on success/failure. On denied permission, show a selectable link; in WeChat use the existing long-press fallback instead of a broken download. |
| Feedback | `.fb-form`, `.fb-react`, `.fb-status` | Label controls and preserve content on failure. Distinct idle, selected, sending, success, retry and unavailable states. Use status text, not color alone. Never request personal information or send feedback as part of smoke tests. |

**Focus and motion standard:** 3px visible ring with a 2–3px offset (blue on paper, gold in lab, alternative ink/paper pair on colored fills); do not suppress native focus before providing a replacement. Functional controls need hover, active, focus-visible and disabled states; an enabled item must not look disabled. Route optional transitions through reduced-motion handling. Use short transitions only where they communicate something, not to delay action.

## 4. Student artwork and mobile constraints

- Treat artwork as student-authored only where verified and parent-approved. Show redacted public variants; no names, signatures, originals, guessed groupings, or private uploads. Blur frontal classroom faces lightly; keep profiles unmasked per studio policy. Treat image alt text, share titles, thumbnails, OG cards, stories and derived media as public surfaces subject to the same rules.
- Every AI image/clip carries **AI remix of a student painting / 学生作品的 AI 再创作** in the media and the adjacent UI as applicable. Color or a hover tooltip is not disclosure. Never attribute AI output to the child or assume portfolio consent authorizes a new film/distribution.
- Prefer WebP with JPEG fallback, explicit image size and responsive sources. Essential navigation/contact and consented portfolio must work without WebGL, third-party fonts, or client-side expression of consent. Never host a variant on an unrestricted resource URL as a fallback.
- For new CSS, define a usable fallback before `color-mix()`, `svh` or other newer features when essential to layout. Keep core interaction inside the WebView; QR and share fallbacks must not require a pop-up. Preserve the preview noindex/share-host behavior and never present UA emulation as a real WeChat test.

## 5. First improvement PRs and release checks

1. **Small foundation PR:** semantic control-border and focus tokens, CJK font roles, and visible focus across nav, gallery, contact and text form controls. Keep gallery colors and the existing layout. Check actual state contrast.
2. **Component adoption:** replace one filter/card flow with the same components and state text; wire any story roles from explicitly approved metadata. Good fallback: current consented portfolio remains visible, with a clear reset for zero results.
3. **Real-device verification:** real WeChat iOS/Android (when available), plus Safari/Chromium mobile and desktop; note real vs simulated. Verify a 320px/200% zoom case, 375/390px viewports, bilingual long strings, keyboard/visible focus, reduced motion and WebGL off, QR and copy/share fallback, and original/AI labeling. Also check that preview remains noindex and that unknown/denied art is excluded at build/public-serving layers, including derived cards.
4. **Skill update once available:** teach the local UI/UX skill to audit real selectors and tokens, distinguish present behavior from changes, require CJK/WeChat and image consent checks, and output component states plus a test matrix with evidence. Do not overwrite that skill before reading its current structure and confirming the destination.

Audit source: homepage, the shared stylesheet, catalog filter/language/share code on preview development, and the project onboarding pack. The private user-local UI/UX skill was not available for this audit; these are proposed additions, not a diff of that skill.
