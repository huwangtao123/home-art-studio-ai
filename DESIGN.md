# It is a studio / 一个工作室

> Visual system v0.2 · Children's art education in Bothell, WA · Direction: the studio sketchbook.

## Visual Theme & Atmosphere

Create the feeling of opening a work-in-progress sketchbook at a small art studio, not browsing a SaaS dashboard or a children's entertainment app. Show the difference between looking closely, trying a material and telling a story. The work is the visual hero; the UI is a quiet frame.

Use warm paper, a clean gallery mat, pencil rules and one small irregular pigment swatch per section. Use CSS gradients or original non-identifying decorative vectors for texture; use no textures under body text or inside artwork. Keep irregular shapes behind content, not as interactive affordances. Never recolor, frame over, or crop away important details of a student's work to fit a brand palette. The homepage lead is the already-reviewed Calico cat on coral selection from the site's consent-aware build. If consent does not allow it, keep the existing fallback, never substitute a copy of the image.

## Color Palette & Roles

| Role | Studio | Clay lab |
| --- | --- | --- |
| Canvas | `#F3EEE4` sketchbook paper | `#14204A` indigo stage |
| Surface | `#FFFDF8` gallery mat | `#202D5A` elevated stage |
| Reading text | `#1A1612` ink | `#FBF6EA` soft cream |
| Secondary text | `#6A645C` graphite | `#CFD9FF` pale lavender |
| Decorative rule, not a control border | `#D9D1C4` | `#536080` |
| Control border | `#6A645C` | `#CFD9FF` |
| Link, focus ring | `#1557D4` cobalt | `#FFD166` marigold |
| Primary action background / text | `#1A1612` / `#FFFDF8` | `#FFD166` / `#14204A` |
| Original label | `#0F6E62` teal | `#94E6D5` |
| Remix label | `#1557D4` cobalt | `#FFD166` |
| Error text | `#A3361C` | `#FFC2A9` |

The lighter Studio theme is the default for parents. Reserve the Clay lab theme for the film/game surface. Coral comes from the featured artwork or one decorative paint dab. Do not use light coral for text, focus, boundaries, or status. Labels, icons, or text must accompany all semantic color.

## Typography Rules

- Latin headings: Iowan Old Style, Palatino, Georgia, serif. Use the serif for short titles, not dense instructions.
- Latin body and controls: Avenir Next, system-ui, Segoe UI, sans-serif. Body 16–18px with 1.55 line-height. Give display copy breathing space instead of shrinking it into a box.
- Simplified Chinese: PingFang SC, Hiragino Sans GB, Microsoft YaHei, Noto Sans CJK SC, system-ui, sans-serif. Give headings 1.22 line-height and don't force uppercase or wide letter-spacing on Chinese. Load no externally hosted fonts.
- Every new visible label and accessibility string has English and Simplified Chinese. Use the site's language toggle and existing content model. Keep button labels short: “Explore classes / 看课程” and “Contact on WeChat / 微信咨询”.

## Spacing & Grid

Use the v0.2 scale: 4, 8, 12, 16, 24, 32, 48, 64px. Controls have an 8px radius, cards 12px, and chips are pill-shaped. Default target is at least 44px in each direction, 48px for primary actions. The keyboard ring is 3px with 3px offset. Never remove it or clip it with overflow.

Mobile gets one reading column. Keep a single large artwork visible before secondary cards. On wide screens use asymmetric sketchbook spreads (artwork plus a short margin note); do not turn every area into a card or carousel. In a gallery, keep each image in its natural proportions within the mat, with plain caption text below.

## Page Hierarchy

1. Home opening: one recognizable work of art, a plain sentence about the studio and a clear path to classes. Keep the WeChat inquiry shortcut available without making it the only way to learn about the studio.
2. Explain learning through “观察 → 动手 → 讲故事 / Notice → Make → Tell.” Use this as an editorial framing only; instructor-approved real class notes and photos tell the story. Never manufacture classes, prices, ages served, availability, quotes or attendance counts.
3. Show courses before the wall of classroom photos. Preserve only verified program facts. Keep the current same-phone WeChat path: original image available for long-press, same-origin large-image link, bilingual recognition/save-from-album instructions.
4. In portfolio cards make the work, material/medium where verified, and provenance easy to see. Character / Environment / Story can be a reviewed browsing lens, not inferred student or class assignment.
5. Clay game: Pick a character, a setting and a surprise; preview the three-beat short and allow replay or a different ending. Make state visible in text. Provide a manual scene advance and respect system reduced motion. Game scenery and characters are fictional and original; no child uploads, camera, sign-in or tracking.

## States & Release Constraints

Use native links, buttons and disclosure elements when possible. Buttons and menu choices work with one tap, keyboard or screen reader. Do not require hover, drag, autoplay or sound. QA at 320px, 390px and desktop, in both languages, with the real QR path in WeChat on a device when available. Prefer same-origin assets and test fallbacks with slow networking and no runtime animation. No Google, YouTube or Twitter resources.

Only display student work with verified parent consent. Pseudonyms only. No real names, signatures, identifiers or private originals. Leave side profiles unmasked; frontal faces get a light soft blur under existing review. Label every relevant AI image or clip “AI remix of a student painting” (中文：学生作品的 AI 再创作). Do not upload actual student references or the full repo for design generation. This document and fictional samples suffice. No unapproved new analytics or external scripts.

## Handoff to OpenDesign and the Website

Paste this file into OpenDesign's Design systems → Create as design guidance. Ask for desktop and mobile concepts using fictional placeholder art. Do not use OpenDesign to publish the website, to edit Cloudflare or to overwrite repository settings. Keep the reviewed CSS tokens and component code as the implementation source. This file is their design brief, not a second independent set of values. Preview reviewed changes through the existing PR/release flow before any production decision.
