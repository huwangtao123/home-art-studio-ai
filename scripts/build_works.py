#!/usr/bin/env python3
"""Build the shareable portfolio from content/catalog.json + content/works.json.

Only works whose student has consent_status "granted" are built. A works.json
row with no catalog row fails the build. Pages, OG cards, tiles and responsive
images for anyone else are skipped and pruned.

Writes into media-stage/ (a local mirror of the R2 variants bucket, served at /media/<key>;
photos are not part of the site bundle or git):
  works/<slug>-<w>.{webp,jpg}   responsive images, EXIF stripped
  og/<slug>.jpg, og/home.jpg, og/wechat-share-300.jpg   share cards
  ai/orig-<slug>-<w>.{webp,jpg} source paintings for the AI lab (content/ai-lab.json)
  og/remix-<name>.jpg           one share card per AI remix
and, under site/:
  work/<slug>/index.html        one page per artwork, with OG/Twitter meta
  remix/<name>/index.html       one share page per AI remix
  index.html                    fills the <!-- gen:... --> blocks

ai/ stills, studio/ and game/ are inputs kept in media-stage/ (restore with
scripts/upload_r2_media.py --pull). --pages-only needs no photos: sizes come from
content/media-manifest.json.

SITE_URL and NOINDEX come from site.config.json, or from site.config.prod.json
when --prod is passed (no hand-editing required).
"""
import html, json, re, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

def _argv_root():
    if "--root" in sys.argv:
        i = sys.argv.index("--root")
        if i + 1 >= len(sys.argv):
            raise SystemExit("build_works.py: --root needs a path")
        return Path(sys.argv[i + 1]).resolve()
    return Path(__file__).resolve().parent.parent

ROOT = _argv_root()
SITE = ROOT / "site"
# Photos and video are never part of the site bundle or git. They are built (or, for AI
# stills, studio photos and the game, kept) in media-stage/ with the same layout as the
# R2 variants bucket (works/, ai/, studio/, og/, game/) and served at /media/<key>.
MEDIA = ROOT / "media-stage"
PREVIEW_CARD_OUTPUT = ROOT / "preview-share-worker"
PREVIEW_CARD_MARKER = "const PREVIEW_CARDS = /* generated preview cards */ {};"
SHARE_HOME = "media/og/home.jpg"
SHARE_WECHAT = "media/og/wechat-share-300.jpg"
PAGES_ONLY = "--pages-only" in sys.argv
PROD = "--prod" in sys.argv
_CFG_NAME = "site.config.prod.json" if PROD else "site.config.json"
CFG = json.loads((ROOT / _CFG_NAME).read_text())
SITE_URL = CFG["SITE_URL"].rstrip("/")
NOINDEX = bool(CFG.get("NOINDEX"))
if PROD:
    if SITE_URL != "https://itsastudio.org":
        raise SystemExit(f"--prod SITE_URL must be https://itsastudio.org, got {SITE_URL}")
    if NOINDEX:
        raise SystemExit("--prod requires NOINDEX false")

DATA = json.loads((ROOT / "content" / "works.json").read_text())
LAB = json.loads((ROOT / "content" / "ai-lab.json").read_text(encoding="utf-8"))
CATALOG = json.loads((ROOT / "content" / "catalog.json").read_text(encoding="utf-8"))
_MF = ROOT / "content" / "media-manifest.json"
MANIFEST = json.loads(_MF.read_text(encoding="utf-8")) if _MF.exists() else {"objects": []}
MANIFEST_BY_KEY = {o["key"]: o for o in MANIFEST.get("objects", [])}

def media_size(key):
    """(w, h) of a media-stage image; falls back to the committed manifest so
    --pages-only works on a checkout that has no photos (CI)."""
    f = MEDIA / key
    if f.exists():
        with Image.open(f) as im:
            return im.size
    o = MANIFEST_BY_KEY.get(key)
    if o and o.get("w") and o.get("h"):
        return (o["w"], o["h"])
    raise SystemExit(f"no media-stage/{key} and no size for it in content/media-manifest.json "
                     f"(restore it with scripts/upload_r2_media.py --pull, or regenerate with --manifest)")

def media_widths(slug):
    """Sorted widths of media/studio/<slug>-<w>.webp, from disk or the manifest."""
    pat = re.compile(r"^studio/%s-(\d+)\.webp$" % re.escape(slug))
    keys = [str(f.relative_to(MEDIA)) for f in (MEDIA / "studio").glob(f"{slug}-*.webp")] if (MEDIA / "studio").exists() else []
    keys = keys or list(MANIFEST_BY_KEY)
    return sorted(int(m.group(1)) for m in (pat.match(k) for k in keys) if m)
WORK_BY_SLUG = {w["slug"]: w for w in CATALOG["works"]}
STUDENTS_BY_CODE = {s["code"]: s for s in CATALOG["students"]}

def save_jpeg_if_changed(path, image, **kwargs):
    """Write a JPEG only when the bytes change, so --pages-only CI diffs stay clean."""
    import io
    path = Path(path)
    buf = io.BytesIO()
    image.save(buf, "JPEG", **kwargs)
    data = buf.getvalue()
    if path.exists() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return True

def student_is_granted(code):
    st = STUDENTS_BY_CODE.get(code or "")
    return bool(st and st.get("consent_status") == "granted")

def source_is_granted(slug):
    """Consent for a portfolio work or a lab source painting, via its student."""
    if not slug:
        return False
    for row in CATALOG["works"]:
        if row["slug"] == slug:
            return student_is_granted(row.get("student_code"))
    for row in CATALOG.get("lab_sources") or []:
        if row["slug"] == slug:
            return student_is_granted(row.get("student_code"))
    return False

def granted_lab_works():
    return [w for w in LAB["works"] if source_is_granted(w["slug"])]

def load_granted_works():
    """Portfolio works come from catalog.json; works.json must have a row for each,
    and only students with consent_status == 'granted' are included. Lab sources
    live in catalog.lab_sources and are not required in works.json."""
    meta = {w["slug"]: w for w in DATA["works"]}
    missing = [slug for slug in meta if slug not in WORK_BY_SLUG]
    if missing:
        raise SystemExit("works.json has no catalog row for: " + ", ".join(missing))
    granted = []
    for row in CATALOG["works"]:
        if row.get("collection") == "lab":
            continue
        slug = row["slug"]
        if slug not in meta:
            raise SystemExit(f"catalog work {slug} has no works.json row")
        code = row.get("student_code") or ""
        student = STUDENTS_BY_CODE.get(code)
        if not student:
            raise SystemExit(f"catalog work {slug} has unknown student {code!r}")
        if student["consent_status"] != "granted":
            continue
        item = dict(meta[slug])
        # catalog is the source for identity; works.json holds titles/src
        item["student_code"] = code
        item["class_slug"] = row.get("class_slug") or "unassigned"
        granted.append(item)
    return granted

WORKS = load_granted_works()
_configured_hero = DATA["hero"]
LAB_HERO = next((w for w in granted_lab_works() if w["slug"] == _configured_hero), None)
if any(w["slug"] == _configured_hero for w in WORKS) or LAB_HERO is not None:
    HERO = _configured_hero
elif WORKS:
    HERO = WORKS[0]["slug"]
    print(f"hero {_configured_hero} is not granted; using {HERO}", file=sys.stderr)
else:
    raise SystemExit("no granted works to build")

PAPER = (243, 238, 228); INK = (26, 22, 18); MUTE = (106, 100, 92); ORIG = (15, 110, 98)
STUDIO_EN, STUDIO_ZH = "It is a studio", "一个工作室"
CREDIT_EN = "Student work · shared with parent consent"
CREDIT_ZH = "学生作品 · 经家长同意分享"
WIDTHS = (400, 640, 800, 1280)

def font(size, bold=False):
    f = "/usr/share/fonts/opentype/noto/NotoSerifCJK-%s.ttc" % ("Bold" if bold else "Regular")
    for i in range(6):
        ft = ImageFont.truetype(f, size, index=i)
        if "SC" in ft.getname()[0]:
            return ft
    return ImageFont.truetype(f, size)

def sans(size, bold=False):
    f = "/usr/share/fonts/opentype/noto/NotoSansCJK-%s.ttc" % ("Bold" if bold else "Regular")
    return ImageFont.truetype(f, size, index=2)

def e(s):
    return html.escape(s, quote=True)


def responsive(w):
    src = Image.open(ROOT / w["src"]); src.load()
    src = src.convert("RGB")
    W, H = src.size
    w["w"], w["h"] = W, H
    outdir = MEDIA / "works"; outdir.mkdir(parents=True, exist_ok=True)
    sizes = sorted({min(W, x) for x in WIDTHS})
    w["sizes"] = []
    for tw in sizes:
        th = round(H * tw / W)
        base = outdir / f"{w['slug']}-{tw}"
        if not PAGES_ONLY:
            im = src.resize((tw, th), Image.LANCZOS) if tw != W else src.copy()
            im.save(f"{base}.webp", "WEBP", quality=72, method=6)
            im.save(f"{base}.jpg", "JPEG", quality=80, optimize=True, progressive=True)
        w["sizes"].append((tw, th))
    w["big"] = f"media/works/{w['slug']}-{sizes[-1]}.jpg"
    return src

def framed(art, max_w, max_h, mat=0.06):
    a = art.copy(); a.thumbnail((max_w, max_h), Image.LANCZOS)
    m = max(10, int(min(a.size) * mat)); fr = max(6, m // 3)
    W, H = a.width + 2 * (m + fr), a.height + 2 * (m + fr)
    f = Image.new("RGB", (W, H), (40, 33, 27))
    ImageDraw.Draw(f).rectangle([fr, fr, W - fr - 1, H - fr - 1], fill=(252, 250, 245))
    f.paste(a, (fr + m, fr + m))
    return f

def drop(canvas, piece, xy, blur=18, off=(0, 14), alpha=110, angle=0):
    if angle:
        piece = piece.convert("RGBA").rotate(angle, resample=Image.BICUBIC, expand=True)
    else:
        piece = piece.convert("RGBA")
    sh = Image.new("RGBA", (piece.width + blur * 4, piece.height + blur * 4), (0, 0, 0, 0))
    mask = piece.split()[3].point(lambda v: alpha if v else 0)
    sh.paste((20, 14, 8, 255), (blur * 2, blur * 2), mask)
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    canvas.alpha_composite(sh, (xy[0] - blur * 2 + off[0], xy[1] - blur * 2 + off[1]))
    canvas.alpha_composite(piece, xy)

def wordmark(d, x, y):
    d.text((x, y), "It is a studio · Bothell", font=font(30, True), fill=INK)
    d.text((x, y + 44), "一个工作室 · 儿童艺术课", font=sans(22), fill=MUTE)

def og_work(w, art):
    c = Image.new("RGBA", (1200, 630), PAPER + (255,))
    d = ImageDraw.Draw(c)
    d.rectangle([700, 0, 1200, 630], fill=(232, 223, 207, 255))
    fr = framed(art, 470, 470)
    x = 700 + (500 - fr.width) // 2 - 40 if fr.width < 520 else 1200 - fr.width - 40
    x = max(560, min(x, 1200 - fr.width - 30)); y = (630 - fr.height) // 2 - 6
    drop(c, fr, (x, y))
    wordmark(d, 64, 60)
    tx = 64; ty = 210
    title = w["title_en"]
    ft = font(56, True)
    while d.textlength(title, font=ft) > x - tx - 40 and ft.size > 34:
        ft = font(ft.size - 4, True)
    d.text((tx, ty), title, font=ft, fill=INK)
    d.text((tx, ty + ft.size + 18), w["title_zh"], font=sans(34, True), fill=INK)
    pill = "STUDENT WORK · 学生作品"; pf = sans(18, True)
    d.rectangle([tx, 430, tx + int(d.textlength(pill, font=pf)) + 24, 462], fill=ORIG + (255,))
    d.text((tx + 12, 433), pill, font=pf, fill=(255, 255, 255))
    d.text((tx, 478), "Kids' art classes · ages 4-6 · 7-10 · 11+", font=sans(22), fill=MUTE)
    d.text((tx, 512), "Bothell, WA 儿童艺术课 · 小班教学", font=sans(22), fill=MUTE)
    out = MEDIA / "og"; out.mkdir(parents=True, exist_ok=True)
    c.convert("RGB").save(out / f"{w['slug']}.jpg", "JPEG", quality=86, optimize=True)

def og_home(arts, output):
    c = Image.new("RGBA", (1200, 630), PAPER + (255,))
    d = ImageDraw.Draw(c)
    d.rectangle([640, 0, 1200, 630], fill=(232, 223, 207, 255))
    picks = arts[:3]
    spots = [((680, 110), -5, 270), ((925, 70), 4, 250), ((790, 235), 2, 290)]
    for art, (xy, ang, size) in zip(picks[1:] + picks[:1], spots):
        fr = framed(art, size, size)
        drop(c, fr, xy, angle=ang)
    d.text((64, 150), "It is a studio", font=font(76, True), fill=INK)
    d.text((64, 250), "一个工作室", font=sans(48, True), fill=INK)
    d.text((64, 340), "Kids' art classes in Bothell, WA", font=sans(28), fill=INK)
    d.text((64, 384), "Bothell 儿童艺术课 · 小班教学", font=sans(28), fill=INK)
    d.text((64, 470), "Ages 4-6 · 7-10 · 11+   See the student portfolio", font=sans(22), fill=MUTE)
    d.text((64, 504), "4-6 岁 · 7-10 岁 · 11 岁以上   学生作品集", font=sans(22), fill=MUTE)
    save_jpeg_if_changed(output, c.convert("RGB"), quality=86, optimize=True)

def og_wechat_thumb(art, output):
    # 300x300 still, used as a share thumbnail in WeChat's in-app browser.
    canvas = Image.new("RGB", (300, 300), PAPER)
    piece = art.copy()
    piece.thumbnail((240, 240), Image.LANCZOS)
    x = (300 - piece.width) // 2
    y = 18
    canvas.paste(piece, (x, y))
    d = ImageDraw.Draw(canvas)
    d.text((24, 262), "It is a studio · Bothell", font=sans(16, True), fill=INK)
    save_jpeg_if_changed(output, canvas, quality=86, optimize=True)

def picture(w, prefix, sizes_attr, eager=False, cls=""):
    webp = ", ".join(f"{prefix}media/works/{w['slug']}-{tw}.webp {tw}w" for tw, _ in w["sizes"])
    jpg = ", ".join(f"{prefix}media/works/{w['slug']}-{tw}.jpg {tw}w" for tw, _ in w["sizes"])
    tw, th = w["sizes"][0]
    load = 'fetchpriority="high" decoding="async"' if eager else 'loading="lazy" decoding="async"'
    return (f'<picture><source type="image/webp" srcset="{webp}" sizes="{sizes_attr}">'
            f'<img class="{cls}" src="{prefix}media/works/{w["slug"]}-{tw}.jpg" srcset="{jpg}" sizes="{sizes_attr}" '
            f'width="{w["w"]}" height="{w["h"]}" {load} alt="{e(w["alt_en"])}" data-alt-en="{e(w["alt_en"])}" data-alt-zh="{e(w["alt_zh"])}"></picture>')

def t2(en, zh, tag="span", cls=""):
    c = f' class="{cls}"' if cls else ""
    return f'<{tag}{c} data-en="{e(en)}" data-zh="{e(zh)}">{e(en)}</{tag}>'

def wechat_thumb(prefix=""):
    # WeChat's in-app browser often uses the first reasonably large image in the body
    # as the share thumbnail; keep this 300x300 near the top and not display:none.
    return (f'<img class="wechat-thumb" src="{prefix}{SHARE_WECHAT}" width="300" height="300" '
            f'alt="{e(STUDIO_EN)} · Bothell">')

def share_buttons(w, prefix):
    # share.js builds the URL at runtime from location.origin + this path, so previews share their own URL
    path = f"/work/{w['slug']}/"
    return (f'<div class="share" data-share-path="{path}" data-share-title="{e(w["title_en"])} · {STUDIO_EN}" '
            f'data-share-title-zh="{e(w["title_zh"])} · {STUDIO_ZH}" data-share-img="{prefix}{w["big"]}" data-share-file="{w["slug"]}.jpg">'
            f'<button type="button" class="share-btn" data-share>{t2("Share", "分享")}</button>'
            f'<button type="button" class="share-btn ghost" data-copy>{t2("Copy link", "复制链接")}</button>'
            f'<a class="share-btn ghost share-save" href="{prefix}{w["big"]}" download="{w["slug"]}-it-is-a-studio.jpg">{t2("Save image", "保存图片")}</a>'
            f'<span class="wechat-save-hint">{t2("In WeChat, long-press the image to save it.", "在微信里长按图片即可保存。")}</span>'
            f'<span class="share-toast" role="status" aria-live="polite"></span></div>')

def credit():
    return t2(CREDIT_EN, CREDIT_ZH, cls="credit-line")

LANG_SCRIPT = """<script>
    (function () {
      var l;
      try { var q = new URLSearchParams(location.search).get("lang"); if (q === "zh" || q === "en") l = q; } catch (e) {}
      if (!l) { try { l = localStorage.getItem("has-demo-lang"); } catch (e2) {} }
      if (l !== "zh" && l !== "en") l = ((navigator.language || "").toLowerCase().indexOf("zh") === 0) ? "zh" : "en";
      document.documentElement.lang = l === "zh" ? "zh-Hans" : "en";
      document.documentElement.setAttribute("data-lang", l);
    })();
  </script>"""

def og_meta(title, desc, url, img, alt, kind="website"):
    return "\n".join((['<meta name="robots" content="noindex, nofollow">'] if NOINDEX else []) + [
        f'<link rel="canonical" href="{url}">',
        f'<meta property="og:type" content="{kind}">',
        f'<meta property="og:site_name" content="{STUDIO_EN} · Bothell">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:description" content="{e(desc)}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:image" content="{img}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{e(alt)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{e(title)}">',
        f'<meta name="twitter:description" content="{e(desc)}">',
        f'<meta name="twitter:image" content="{img}">',
        f'<meta name="twitter:image:alt" content="{e(alt)}">',
    ])

def work_page(w, i):
    n = len(WORKS); prev = WORKS[(i - 1) % n]; nxt = WORKS[(i + 1) % n]
    code, cls = catalog_meta(w)
    p = "../../"
    url = f"{SITE_URL}/work/{w['slug']}/"
    title = f"{w['title_en']} / {w['title_zh']} · Student work · {STUDIO_EN}"
    desc = f"{w['caption_en']} Student work from {STUDIO_EN}, a kids' art studio in Bothell, WA. Shared with parent consent."
    meta = og_meta(title, desc, url, f"{SITE_URL}/media/og/{w['slug']}.jpg", f"{w['title_en']}, a framed student painting. {STUDIO_EN} · Bothell", kind="article")
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{e(title)}</title>
  <meta name="description" content="{e(desc)}">
  {meta}
  <link rel="icon" href="{p}favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="{p}style.css">
  {LANG_SCRIPT}
</head>
<body class="work-page" data-page="work" data-title-en="{e(title)}" data-title-zh="{e(w['title_zh'] + ' · 学生作品 · 一个工作室')}">
  {wechat_thumb(p)}
  <header class="mast">
    <a class="wordmark" href="{p}index.html">It is a studio <span>Bothell</span></a>
    <nav aria-label="Pages">
      <a href="{p}index.html#portfolio">{t2("Portfolio", "作品集")}</a>
      <a href="{p}index.html#ai">{t2("Try AI", "AI 体验")}</a>
      <a href="{p}index.html#contact">{t2("Contact", "联系")}</a>
    </nav>
    <button type="button" class="lang-toggle" id="lang-toggle" data-en="中文" data-zh="EN" data-i18n-aria="langBtnAria" aria-label="Switch to Chinese">中文</button>
  </header>
  <main class="work">
    <figure class="work-figure">
      <div class="frame">{picture(w, p, "(min-width: 900px) 56vw, 92vw", eager=True)}</div>
    </figure>
    <div class="work-copy">
      <p class="kicker">{t2("Student portfolio", "学生作品集")}</p>
      <h1>{t2(w["title_en"], w["title_zh"])}</h1>
      <p class="work-cap">{t2(w["caption_en"], w["caption_zh"])}</p>
      <p class="work-byline">{t2("Student " + (code or "—") + " · Unassigned class. Shared with parent consent.", "学生 " + (code or "—") + " · 未分班。经家长同意分享。")}
        {("<a href=\"" + p + "student/" + code + "/\">" + t2("More by " + code, "查看 " + code + " 的作品") + "</a>") if code else ""}</p>
      <p class="work-credit">{credit()}</p>
      {share_buttons(w, p)}
      <aside class="cta-box">
        <p class="cta-title">{t2("Kids' art classes in Bothell", "Bothell 儿童艺术课")}</p>
        <p>{t2("Ages 4-6, 7-10 and 11+. Small groups, with room for individual guidance.", "4-6 岁、7-10 岁、11 岁以上。小班教学，方便个别指导。")}</p>
        <p class="cta-row"><a class="btn-solid" href="{p}index.html#contact">{t2("Ask about classes on WeChat", "微信咨询课程")}</a>
        <a class="btn-text" href="{p}index.html#portfolio">{t2("See the portfolio", "看作品集")}</a></p>
      </aside>
      <nav class="work-nav" aria-label="More works">
        <a href="../{prev['slug']}/">← {t2(prev["title_en"], prev["title_zh"])}</a>
        <a href="../{nxt['slug']}/">{t2(nxt["title_en"], nxt["title_zh"])} →</a>
      </nav>
    </div>
  </main>
  {feedback_block("work", p, only={"work", "portfolio", "other"})}
  <footer>
    <p>{t2("Student paintings shown with no names or signatures. Children's faces are softly blurred where shown.", "学生作品不含姓名或签名，照片中朝向镜头的孩子面部已做轻度柔化。")}</p>
    <p><a class="back-link" href="{p}index.html">{t2("Back to It is a studio", "返回一个工作室")}</a></p>
  </footer>
  <script src="{p}js/i18n.js"></script>
  <script src="{p}js/share.js"></script>
  <script src="{p}js/feedback.js" defer></script>
</body>
</html>
"""

def catalog_meta(w):
    row = WORK_BY_SLUG.get(w["slug"]) or {}
    return row.get("student_code", ""), row.get("class_slug", "unassigned")

def tile(w, prefix=""):
    code, cls = catalog_meta(w)
    meta = (f'<p class="tile-meta"><a href="{prefix}student/{code}/">{t2("Student " + code, "学生 " + code)}</a>'
            f' · <a href="{prefix}class/{cls}/">{t2("Unassigned class", "未分班")}</a></p>' if code else "")
    return f"""<figure class="work-tile" data-slug="{w['slug']}" data-student="{code}" data-class="{cls}">
          <a class="tile-link" href="{prefix}work/{w['slug']}/">{picture(w, prefix, "(min-width: 900px) 30vw, (min-width: 600px) 45vw, 46vw")}</a>
          <figcaption>
            <a class="tile-title" href="{prefix}work/{w['slug']}/">{t2(w["title_en"], w["title_zh"])}</a>
            {meta}
            <span class="tile-credit">{credit()}</span>
            {share_buttons(w, prefix)}
          </figcaption>
        </figure>"""

def catalog_filters():
    chips = ['<button type="button" class="filter-chip is-on" data-filter="all" aria-pressed="true">' + t2("All works", "全部作品") + "</button>"]
    chips.append('<button type="button" class="filter-chip" data-filter="class" data-value="unassigned" aria-pressed="false">' + t2("Class: Unassigned", "班级：未分班") + "</button>")
    codes = []
    seen = set()
    for w in WORKS:
        code, _ = catalog_meta(w)
        if code and code not in seen:
            seen.add(code); codes.append(code)
    for code in codes:
        chips.append(f'<a class="filter-chip filter-link" href="student/{code}/">{t2("Student " + code, "学生 " + code)}</a>')
    return ('<div class="catalog-bar" data-catalog-bar>'
            '<p class="catalog-note">' + t2(
                "Student codes (S01–S09) are placeholders. We do not yet know which child made which work, or which class it belongs to.",
                "学生编号（S01–S09）只是占位。我们还不知道哪幅作品是哪个孩子的，也不知道属于哪个班级。"
            ) + "</p>"
            '<div class="filter-row" role="group" aria-label="Filter works">' + "".join(chips) + "</div>"
            '<p class="catalog-status" data-catalog-status role="status"></p>'
            "</div>")

def hero_block(w, lab_source=False):
    title = t2(w["title_en"], w["title_zh"])
    if lab_source:
        # Reuse the existing redacted public painting; never link the private source.
        asset = f"media/ai/orig-{w['slug']}-640"
        art = (f'<picture><source type="image/webp" srcset="{asset}.webp">'
               f'<img src="{asset}.jpg" width="{w["w"]}" height="{w["h"]}" '
               f'fetchpriority="high" decoding="async" alt="{e(w["alt_en"])}" '
               f'data-alt-en="{e(w["alt_en"])}" data-alt-zh="{e(w["alt_zh"])}"></picture>')
    else:
        art = picture(w, "", "(min-width: 900px) 44vw, 86vw", eager=True)
        title = f'<a href="work/{w["slug"]}/">{title}</a>'
    return f"""<figure class="mhero-art">
          <div class="frame">{art}</div>
          <figcaption>{credit()} · {title}</figcaption>
        </figure>"""

def studio_photos_block():
    from PIL import Image
    items = json.loads((ROOT / "content" / "studio-photos.json").read_text(encoding="utf-8"))
    out = []
    for it in items:
        s = it["slug"]
        ws = media_widths(s)
        W, H = media_size(f"studio/{s}-{ws[-1]}.jpg")
        webp = ", ".join(f"media/studio/{s}-{w}.webp {w}w" for w in ws)
        jpg = ", ".join(f"media/studio/{s}-{w}.jpg {w}w" for w in ws)
        sizes = "(min-width: 900px) 30vw, 46vw"
        out.append(f'''<figure class="sp"><picture><source type="image/webp" srcset="{webp}" sizes="{sizes}"><img src="media/studio/{s}-{ws[0]}.jpg" srcset="{jpg}" sizes="{sizes}" width="{W}" height="{H}" loading="lazy" decoding="async" alt="{e(it["alt_en"])}" data-alt-en="{e(it["alt_en"])}" data-alt-zh="{e(it["alt_zh"])}"></picture></figure>''')
    return '<div class="studio-photos">\n' + "\n".join(out) + '\n</div>\n<p class="sp-credit">' + t2("Real photos from our classes, not AI. Children's faces are softly blurred where shown.", "课堂真实照片，非 AI 生成。朝向镜头的孩子面部已做轻度柔化。") + "</p>"


# ---------------------------------------------------------------- AI lab
AI_LABEL = "AI remix of a student painting / 学生作品的 AI 再创作"
AI_BLUE = (21, 87, 212)

def lab_orig(w):
    src = Image.open(ROOT / w["orig"]); src.load(); src = src.convert("RGB")
    w["w"], w["h"] = src.size
    out = MEDIA / "ai"; out.mkdir(parents=True, exist_ok=True)
    for tw in (640, 1024):
        tw2 = min(tw, src.width); th = round(src.height * tw2 / src.width)
        base = out / f"orig-{w['slug']}-{tw}"
        if not PAGES_ONLY:
            im = src.resize((tw2, th), Image.LANCZOS) if tw2 != src.width else src.copy()
            if tw == 640: im.save(f"{base}.webp", "WEBP", quality=74, method=6)
            im.save(f"{base}.jpg", "JPEG", quality=80, optimize=True, progressive=True)
    return src

def remix_size(r):
    return media_size(f"ai/{r['name']}.jpg")

def og_remix(w, r, orig):
    c = Image.new("RGBA", (1200, 630), PAPER + (255,)); d = ImageDraw.Draw(c)
    d.rectangle([640, 0, 1200, 630], fill=(232, 223, 207, 255))
    ai = Image.open(MEDIA / "ai" / f"{r['name']}.jpg").convert("RGB")
    a = ai.copy(); a.thumbnail((500, 520), Image.LANCZOS)
    drop(c, a, (1200 - a.width - 32, max(40, (630 - a.height) // 2)))
    wordmark(d, 48, 40)
    col_w = 560
    title, ft = r["en"], font(44, True)
    while d.textlength(title, font=ft) > col_w and ft.size > 28:
        ft = font(ft.size - 2, True)
    d.text((48, 150), title, font=ft, fill=INK)
    sub = f"{r['zh']} · {w['title_zh']}"
    sf = sans(26, True)
    while d.textlength(sub, font=sf) > col_w and sf.size > 18:
        sf = sans(sf.size - 1, True)
    d.text((48, 150 + ft.size + 10), sub, font=sf, fill=INK)
    pf = sans(16, True); pill = "AI REMIX OF A STUDENT PAINTING"
    py = 150 + ft.size + 10 + sf.size + 22
    d.rectangle([48, py, 48 + int(d.textlength(pill, font=pf)) + 24, py + 30], fill=AI_BLUE + (255,))
    d.text((60, py + 3), pill, font=pf, fill=(255, 255, 255))
    d.text((48, py + 36), "学生作品的 AI 再创作", font=sans(20, True), fill=AI_BLUE)
    fr = framed(orig, 160, 160)
    drop(c, fr, (48, 430))
    d.text((48 + fr.width + 16, 468), "Original student painting", font=sans(18), fill=MUTE)
    d.text((48 + fr.width + 16, 496), "学生原作", font=sans(18), fill=MUTE)
    d.text((48 + fr.width + 16, 540), "Kids' art classes · Bothell, WA", font=sans(16), fill=MUTE)
    (MEDIA / "og").mkdir(parents=True, exist_ok=True)
    c.convert("RGB").save(MEDIA / "og" / f"remix-{r['name']}.jpg", "JPEG", quality=86, optimize=True)

def remix_share(w, r, prefix):
    path = f"/remix/{r['name']}/"
    return (f'<div class="share" data-share-path="{path}" data-share-title="{e(r["en"])} · AI remix of a student painting · {STUDIO_EN}" '
            f'data-share-title-zh="{e(r["zh"])} · 学生作品的 AI 再创作 · {STUDIO_ZH}" data-share-text="AI remix of a student painting from {STUDIO_EN}, Bothell" '
            f'data-share-text-zh="{STUDIO_ZH}（Bothell）学生作品的 AI 再创作" data-share-img="{prefix}media/ai/{r["name"]}.jpg" data-share-file="{r["name"]}-ai-remix.jpg">'
            f'<button type="button" class="share-btn" data-share>{t2("Share this remix", "分享这张")}</button>'
            f'<button type="button" class="share-btn ghost" data-copy>{t2("Copy link", "复制链接")}</button>'
            f'<a class="share-btn ghost share-save" data-save href="{prefix}media/ai/{r["name"]}.jpg" download="{r["name"]}-ai-remix.jpg">{t2("Save image", "保存图片")}</a>'
            f'<span class="wechat-save-hint">{t2("In WeChat, long-press the image to save it.", "在微信里长按图片即可保存。")}</span>'
            f'<span class="share-toast" role="status" aria-live="polite"></span></div>')

FEEDBACK_SECTIONS = [("home", "This page", "这个页面"), ("ai-lab", "AI remix lab", "AI 再创作体验"), ("portfolio", "Portfolio", "作品集"),
                     ("studio", "Classes and photos", "课程和照片"), ("game", "Mini-game", "小游戏"), ("remix", "This remix", "这张再创作"),
                     ("work", "This painting", "这幅作品"), ("other", "Something else", "其他")]

def feedback_block(default="home", prefix="", only=None):
    opts = "".join(f'<option value="{k}"{" selected" if k == default else ""} data-en="{e(en)}" data-zh="{e(zh)}">{e(en)}</option>'
                   for k, en, zh in FEEDBACK_SECTIONS if (only is None or k in only))
    return f"""<section id="feedback" class="fb" hidden aria-labelledby="fb-title">
      <form class="fb-form" data-feedback data-endpoint="/api/feedback" novalidate>
        <h2 id="fb-title" class="fb-title">{t2("How was it? Tell us in one tap.", "感觉怎么样？点一下告诉我们。")}</h2>
        <p class="fb-sub">{t2("Your feedback helps this demo keep getting better.", "你的反馈会让这个演示持续变好。")}</p>
        <div class="fb-reacts" role="group" data-aria-en="Pick a reaction" data-aria-zh="选择一个反应" aria-label="Pick a reaction">
          <button type="button" class="fb-react" data-reaction="love" aria-pressed="false"><span class="fb-emoji" aria-hidden="true">❤️</span>{t2("Love it", "很喜欢")}</button>
          <button type="button" class="fb-react" data-reaction="like" aria-pressed="false"><span class="fb-emoji" aria-hidden="true">🙂</span>{t2("Nice", "不错")}</button>
          <button type="button" class="fb-react" data-reaction="unsure" aria-pressed="false"><span class="fb-emoji" aria-hidden="true">🤔</span>{t2("Not sure", "有疑问")}</button>
        </div>
        <div class="fb-more">
          <label class="fb-label" for="fb-section">{t2("About", "关于")}</label>
          <select id="fb-section" name="section" class="fb-select">{opts}</select>
          <label class="fb-label" for="fb-comment">{t2("Comment (optional)", "留言（可选）")}</label>
          <textarea id="fb-comment" name="comment" class="fb-text" maxlength="500" rows="3" data-ph-en="What worked, what was confusing?" data-ph-zh="哪里好，哪里看不懂？" placeholder="What worked, what was confusing?" aria-describedby="fb-privacy"></textarea>
          <p class="fb-meta"><span id="fb-privacy" class="fb-privacy">{t2("Please don't write names, emails, phone numbers or other personal details. We only keep your reaction, comment, the section, page and language, and an anonymous code used only to limit spam.", "请不要写姓名、邮箱、电话等个人信息。我们只保存你的反应、留言、版块、页面和语言，以及一个仅用于限制垃圾信息的匿名代码。")}</span> <span class="fb-count" aria-live="off">0/500</span></p>
          <div class="fb-hp" aria-hidden="true"><label>Notes <input type="text" name="hp_note" tabindex="-1" autocomplete="off"></label></div>
          <button type="submit" class="btn-solid fb-send">{t2("Send feedback", "发送反馈")}</button>
        </div>
        <p class="fb-status" role="status" aria-live="polite"></p>
      </form>
    </section>"""

def remix_page(w, r, all_remixes):
    p = "../../"
    url = f"{SITE_URL}/remix/{r['name']}/"
    title = f"{r['en']} · AI remix of a student painting · {STUDIO_EN}"
    desc = f"{r['en']}: an AI remix of the student painting \u201c{w['title_en']}\u201d, made with AI and clearly labeled. Not the child's own work. {STUDIO_EN}, kids' art classes in Bothell, WA."
    meta = og_meta(title, desc, url, f"{SITE_URL}/media/og/remix-{r['name']}.jpg", f"{r['en']} AI remix next to the original student painting. AI remix of a student painting.", kind="article")
    W, H = remix_size(r)
    others = " ".join(f'<a class="chip-link{" is-on" if o["name"] == r["name"] else ""}" href="../{o["name"]}/">{t2(o["en"], o["zh"])}</a>' for o in all_remixes)
    cap_en = "An AI remix of the student painting \u201c" + w["title_en"] + "\u201d. Made with AI from the painting, not by the child, and never presented as the child's own work."
    cap_zh = "根据学生作品「" + w["title_zh"] + "」用 AI 再创作。这不是孩子画的，也不会被当成孩子的作品。"
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{e(title)}</title>
  <meta name="description" content="{e(desc)}">
  {meta}
  <link rel="icon" href="{p}favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="{p}style.css">
  {LANG_SCRIPT}
</head>
<body class="work-page remix-page" data-page="work" data-title-en="{e(title)}" data-title-zh="{e(r['zh'] + ' · 学生作品的 AI 再创作 · 一个工作室')}">
  {wechat_thumb(p)}
  <header class="mast">
    <a class="wordmark" href="{p}index.html">It is a studio <span>Bothell</span></a>
    <nav aria-label="Pages">
      <a href="{p}index.html#ai">{t2("Try AI", "AI 体验")}</a>
      <a href="{p}index.html#portfolio">{t2("Portfolio", "作品集")}</a>
      <a href="{p}index.html#contact">{t2("Contact", "联系")}</a>
    </nav>
    <button type="button" class="lang-toggle" id="lang-toggle" data-en="中文" data-zh="EN" data-i18n-aria="langBtnAria" aria-label="Switch to Chinese">中文</button>
  </header>
  <main class="work">
    <figure class="work-figure">
      <div class="frame frame-ai"><img src="{p}media/ai/{r['name']}-640.jpg" srcset="{p}media/ai/{r['name']}-640.jpg 640w, {p}media/ai/{r['name']}.jpg {W}w" sizes="(min-width: 900px) 56vw, 92vw" width="{W}" height="{H}" fetchpriority="high" decoding="async" alt="{e(r['alt_en'])}" data-alt-en="{e(r['alt_en'])}" data-alt-zh="{e(r['alt_zh'])}"></div>
      <figcaption class="ai-label-line"><span class="tag tag-ai">AI</span> {AI_LABEL}</figcaption>
    </figure>
    <div class="work-copy">
      <p class="kicker">{t2("AI remix lab", "AI 再创作体验")}</p>
      <h1>{t2(r["en"], r["zh"])}</h1>
      <p class="work-cap">{t2(cap_en, cap_zh)}</p>
      <figure class="remix-orig">
        <img src="{p}media/ai/orig-{w['slug']}-640.jpg" width="{w['w']}" height="{w['h']}" loading="lazy" decoding="async" alt="{e(w['alt_en'])}" data-alt-en="{e(w['alt_en'])}" data-alt-zh="{e(w['alt_zh'])}">
        <figcaption><span class="tag tag-orig">{t2("Original", "原作")}</span> {credit()}</figcaption>
      </figure>
      {remix_share(w, r, p)}
      <p class="remix-more">{t2("More looks:", "更多风格：")} {others}</p>
      <p class="cta-row"><a class="btn-solid" href="{p}index.html#ai">{t2("Try the AI remix lab", "去试试 AI 再创作")}</a>
      <a class="btn-text" href="{p}index.html#contact">{t2("Ask about classes on WeChat", "微信咨询课程")}</a></p>
    </div>
  </main>
  {feedback_block("remix", p, only={"remix", "ai-lab", "other"})}
  <footer>
    <p>{t2("Every AI image is labeled \u201cAI remix of a student painting\u201d and is never presented as a child's own work. No uploads: these remixes were made in advance.", "每张 AI 图都标明「学生作品的 AI 再创作」，不会被当成孩子的作品。不接受上传：这些再创作都是事先做好的。")}</p>
    <p><a class="back-link" href="{p}index.html">{t2("Back to It is a studio", "返回一个工作室")}</a></p>
  </footer>
  <script src="{p}js/i18n.js"></script>
  <script src="{p}js/share.js"></script>
  <script src="{p}js/feedback.js" defer></script>
</body>
</html>
"""

def lab_pick(i, w):
    on = i == 0
    return (f'<button type="button" class="lab-pick{" is-on" if on else ""}" data-work="{i}" aria-pressed="{"true" if on else "false"}">'
            f'<img data-src="media/ai/orig-{w["slug"]}-640.webp" width="{w["w"]}" height="{w["h"]}" alt="" decoding="async">'
            f'{t2(w["title_en"], w["title_zh"], cls="lab-pick-name")}</button>')


def prune_ungranted_lab_assets(kept_remix_names):
    """Remove remix pages/cards, AI stills, the character sheet and the clip
    when their source painting is not granted."""
    ai = MEDIA / "ai"
    if not ai.exists():
        return
    granted_slugs = {w["slug"] for w in granted_lab_works()}
    # orig-<slug>-* for denied lab sources
    for w in LAB["works"]:
        if w["slug"] in granted_slugs:
            continue
        for f in ai.glob(f"orig-{w['slug']}-*"):
            f.unlink()
        for r in w["remixes"]:
            for f in ai.glob(f"{r['name']}*"):
                f.unlink()
            og = MEDIA / "og" / f"remix-{r['name']}.jpg"
            if og.exists():
                og.unlink()
    ch = LAB["character"]
    if not source_is_granted(ch.get("from")):
        for f in ai.glob(f"{ch['name']}*"):
            f.unlink()
    clip = LAB["clip"]
    # The clip is assembled from the character's source painting.
    if not source_is_granted(ch.get("from")):
        for name in (clip.get("file"), clip.get("poster")):
            if name:
                f = ai / name
                if f.exists():
                    f.unlink()


def write_game():
    """Render the standalone preview game, or the consent-gated legacy production game."""
    from_slug = (CATALOG.get("game") or {}).get("from") or ""
    game_dir = SITE / "game"
    game_dir.mkdir(parents=True, exist_ok=True)
    legacy_granted = source_is_granted(from_slug)
    if not PROD or legacy_granted:
        name = "legacy-game.html" if PROD else "story-game.html"
        template = (ROOT / "scripts" / "templates" / name).read_text(encoding="utf-8")
        (game_dir / "index.html").write_text(template, encoding="utf-8")
        if not legacy_granted:
            prune_legacy_game_assets()
        return
    # Fallback page with no painting assets.
    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>Game unavailable · {STUDIO_EN}</title>
  {('<meta name="robots" content="noindex, nofollow">' if NOINDEX else '')}
  <link rel="icon" href="../favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="../style.css">
</head>
<body class="game-page">
  <main style="padding:2rem 1.2rem;max-width:40rem;margin:0 auto">
    <p><a class="back-link" href="../index.html">{t2("Back to It is a studio", "返回一个工作室")}</a></p>
    <h1>{t2("This game is not available.", "这个小游戏暂时不可用。")}</h1>
  </main>
  <script src="../js/i18n.js"></script>
</body>
</html>
"""
    # If the current build is a preview with noindex already handled by og inject,
    # still keep this stub index. Don't leave painting files linked.
    if game_dir.exists():
        (game_dir / "index.html").write_text(html, encoding="utf-8")
    prune_legacy_game_assets()


def prune_legacy_game_assets():
    media_game = MEDIA / "game"
    for f in [media_game / "board-bg.jpg", media_game / "lumi.webp"]:
        if f.exists():
            f.unlink()
    sprites = media_game / "sprites"
    if sprites.exists():
        import shutil
        shutil.rmtree(sprites)


def ailab_block():
    works = granted_lab_works(); ch = LAB["character"]; clip = LAB["clip"]
    if not works:
        return "<!-- AI lab omitted: no granted source paintings -->\n"
    show_character = source_is_granted(ch.get("from"))
    show_clip = show_character  # clip is built from the same source as the character
    show_game = source_is_granted((CATALOG.get("game") or {}).get("from"))
    data = {"works": []}
    for w in works:
        data["works"].append({"slug": w["slug"], "en": w["title_en"], "zh": w["title_zh"], "w": w["w"], "h": w["h"],
                              "altEn": w["alt_en"], "altZh": w["alt_zh"],
                              "remixes": [{"name": r["name"], "en": r["en"], "zh": r["zh"], "altEn": r["alt_en"], "altZh": r["alt_zh"],
                                           "w": remix_size(r)[0], "h": remix_size(r)[1]} for r in w["remixes"]]})
    w0 = works[0]; r0 = w0["remixes"][0]; W0, H0 = remix_size(r0)
    picks = "".join(lab_pick(i, w) for i, w in enumerate(works))
    chips = "".join(f'<button type="button" class="lab-style{" is-on" if j == 0 else ""}" data-idx="{j}" aria-pressed="{"true" if j == 0 else "false"}">{t2(r["en"], r["zh"])}</button>' for j, r in enumerate(w0["remixes"]))
    links = " · ".join(f'<a href="remix/{r["name"]}/">{t2(r["en"], r["zh"])}</a>' for w in works for r in w["remixes"])
    payload = json.dumps(data, ensure_ascii=False).replace("</", r"<\/")
    lab_more = ""
    if show_character or show_clip:
        parts = ['<div class="lab-more">']
        if show_character:
            cw, chh = media_size(f"ai/{ch['name']}.jpg")
            parts.append(
                f'<figure class="lab-card">'
                f'<img data-src="media/ai/{ch["name"]}-640.webp" data-srcset="media/ai/{ch["name"]}-640.webp 640w, media/ai/{ch["name"]}.jpg {cw}w" sizes="(min-width: 900px) 460px, 92vw" width="{cw}" height="{chh}" alt="{e(ch["alt_en"])}" data-alt-en="{e(ch["alt_en"])}" data-alt-zh="{e(ch["alt_zh"])}" decoding="async">'
                f'<figcaption><p class="lab-step-t"><span class="lab-n">4</span>{t2("Meet " + ch["name_en"] + " / " + ch["name_zh"], "认识" + ch["name_zh"] + " / " + ch["name_en"])}</p>'
                f'<p class="lab-cap">{t2(ch["intro_en"], ch["intro_zh"])}</p>'
                f'<p class="lab-ai-line"><span class="tag tag-ai">AI</span> {AI_LABEL}</p></figcaption></figure>'
            )
        if show_clip:
            parts.append(
                f'<figure class="lab-card">'
                f'<video class="lab-video" muted playsinline webkit-playsinline="true" loop preload="none" controls data-lab-poster="media/ai/{clip["poster"]}" width="1280" height="720">'
                f'<source data-src="media/ai/{clip["file"]}" type="video/mp4"></video>'
                f'<figcaption><p class="lab-step-t"><span class="lab-n">5</span>{t2("A 10-second clip to send to family", "一段 10 秒小片，发给家人")}</p>'
                f'<p class="lab-cap">{t2("From the original painting to three AI looks and the new character. Labeled as an AI remix of a student painting.", "从原作到三种 AI 风格，再到新角色。已标明这是学生作品的 AI 再创作。")}</p>'
                f'<p class="lab-ai-line"><span class="tag tag-ai">AI</span> {AI_LABEL}</p></figcaption></figure>'
            )
        parts.append("</div>")
        lab_more = "".join(parts)
    lab_play = ""
    if not PROD or show_game:
        lab_play = (
            '<div class="lab-play"><a class="btn-solid" href="game/">'
            + (t2("Play the find-the-fish game", "玩「找小鱼」小游戏") if PROD
               else t2("Open Materials Cabinet", "打开「材料盲盒」"))
            + '</a><p class="lab-cap">'
            + (t2("A tap game for kids, with a fish from a student painting.", "给孩子的点点小游戏，小鱼来自学生作品。") if PROD
               else t2("Open a packet, then collage and fold-print on paper.", "拆开材料包，拼贴并在纸上对折试印。"))
            + "</p></div>"
        )
    return f"""<section id="ai" class="ailab" data-chapter-key="chapterWeek1" aria-labelledby="ailab-title">
      <div class="ailab-in">
        <header class="ailab-head">
          <p class="kicker ailab-kicker"><span class="tag tag-ai">AI</span> {t2("AI extension · try it yourself", "AI 延展 · 亲手试试")}</p>
          <h2 id="ailab-title" class="ailab-title">{t2("Turn a student painting into something new.", "把一幅学生作品，变成新的作品。")}</h2>
          <p class="ailab-intro">{t2("Pick a painting, tap a style, drag to compare, then meet the character and share your favorite. Every remix was made in advance with AI from a student painting and is clearly labeled. Nothing is uploaded.", "选一幅画，点一个风格，拖动对比，再认识画里长出来的小角色，把喜欢的分享出去。每张再创作都是事先用 AI 根据学生作品做好的，并清楚标注。不需要上传任何东西。")}</p>
        </header>
        <div class="lab" data-ailab>
          <script type="application/json" class="lab-data">{payload}</script>
          <div class="lab-controls">
            <div class="lab-step"><p class="lab-step-t"><span class="lab-n">1</span>{t2("Pick a painting", "选一幅画")}</p>
              <div class="lab-picks" role="group" data-aria-en="Student painting" data-aria-zh="学生作品" aria-label="Student painting">{picks}</div></div>
            <div class="lab-step"><p class="lab-step-t"><span class="lab-n">2</span>{t2("Pick a style", "选一个风格")}</p>
              <div class="lab-styles" role="group" data-aria-en="AI style" data-aria-zh="AI 风格" aria-label="AI style">{chips}</div></div>
          </div>
          <div class="lab-stage">
            <div class="compare lab-compare" data-compare style="--ar:{W0}/{H0}">
              <img class="compare-ai" data-src="media/ai/{r0['name']}-640.jpg" data-srcset="media/ai/{r0['name']}-640.jpg 640w, media/ai/{r0['name']}.jpg {W0}w" sizes="(min-width: 900px) 600px, 92vw" width="{W0}" height="{H0}" alt="{e(r0['alt_en'])}" draggable="false">
              <div class="compare-orig-wrap">
                <img class="compare-orig" data-src="media/ai/orig-{w0['slug']}-640.jpg" data-srcset="media/ai/orig-{w0['slug']}-640.jpg 640w, media/ai/orig-{w0['slug']}-1024.jpg 1024w" sizes="(min-width: 900px) 600px, 92vw" width="{w0['w']}" height="{w0['h']}" alt="{e(w0['alt_en'])}" draggable="false">
              </div>
              <div class="compare-handle" aria-hidden="true"></div>
              <input class="compare-range" type="range" min="0" max="100" value="50" data-aria-en="Drag to compare the original painting with the AI remix" data-aria-zh="拖动对比原作和 AI 再创作" aria-label="Drag to compare the original painting with the AI remix">
              <span class="compare-tag left"><span class="tag tag-orig">{t2("Original", "原作")}</span></span>
              <span class="compare-tag right"><span class="tag tag-ai">{t2("AI remix", "AI 再创作")}</span></span>
              <p class="lab-compare-label"><span class="tag tag-ai">AI</span> {AI_LABEL}</p>
            </div>
            <p class="lab-label"><span class="tag tag-ai">AI</span> {AI_LABEL} · <span class="lab-now" data-en="{e(r0['en'])}" data-zh="{e(r0['zh'])}">{e(r0['en'])}</span></p>
            <p class="lab-hint">{t2("Drag the handle: left is the original painting, right is the AI remix.", "拖动中间的圆点：左边是原作，右边是 AI 再创作。")}</p>
            <div class="lab-share"><p class="lab-step-t"><span class="lab-n">3</span>{t2("Share or save this remix", "分享或保存这张")}</p>
              {remix_share(w0, r0, "")}</div>
          </div>
          {lab_more}
          {lab_play}
          <p class="lab-links">{t2("All remix pages:", "全部再创作页面：")} {links}</p>
        </div>
      </div>
    </section>"""

def catalog_list_page(kind, ident, title_en, title_zh, intro_en, intro_zh, items):
    p = "../../"
    is_student = kind == "student"
    url = f"{SITE_URL}/{kind}/{ident}/"
    title = f"{title_en} / {title_zh} · {STUDIO_EN}"
    desc = intro_en
    meta = og_meta(title, desc, url, f"{SITE_URL}/{SHARE_HOME}", f"{STUDIO_EN} · Bothell")
    tiles = "\n".join(tile(w, p) for w in items) or ("<p>" + t2("No consented works to show.", "暂无已获同意展示的作品。") + "</p>")
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
  <title>{e(title)}</title>
  <meta name="description" content="{e(desc)}">
  {meta}
  <link rel="icon" href="{p}favicon.svg" type="image/svg+xml">
  <link rel="stylesheet" href="{p}style.css">
  {LANG_SCRIPT}
</head>
<body class="catalog-page" data-page="catalog">
  {wechat_thumb(p)}
  <header class="mast">
    <a class="wordmark" href="{p}index.html">It is a studio <span>Bothell</span></a>
    <nav aria-label="Pages">
      <a href="{p}index.html#portfolio">{t2("Portfolio", "作品集")}</a>
      <a href="{p}index.html#contact">{t2("Contact", "联系")}</a>
    </nav>
    <button type="button" class="lang-toggle" id="lang-toggle" data-en="中文" data-zh="EN" data-i18n-aria="langBtnAria" aria-label="Switch to Chinese">中文</button>
  </header>
  <main class="catalog-main" data-catalog>
    <header class="sec-head">
      <p class="kicker">{t2("Student portfolio", "学生作品集")}</p>
      <h1>{t2(title_en, title_zh)}</h1>
      <p>{t2(intro_en, intro_zh)}</p>
    </header>
    <div class="works">{tiles}</div>
    <p><a class="back-link" href="{p}index.html#portfolio">{t2("Back to the portfolio", "返回作品集")}</a></p>
  </main>
  <footer>
    <p>{t2("Student paintings shown with no names or signatures. Children\'s faces are softly blurred where shown.", "学生作品不含姓名或签名，照片中朝向镜头的孩子面部已做轻度柔化。")}</p>
  </footer>
  <script src="{p}js/i18n.js"></script>
  <script src="{p}js/share.js"></script>
  <script src="{p}js/catalog.js" defer></script>
</body>
</html>
"""

def prune(dirname, keep):
    import shutil
    base = SITE / dirname
    if not base.exists(): return
    for d in base.iterdir():
        if d.is_dir() and d.name not in keep: shutil.rmtree(d)


def inject(text, name, block):
    pat = re.compile(r"(<!-- gen:%s -->)(.*?)(<!-- /gen:%s -->)" % (name, name), re.S)
    if not pat.search(text):
        raise SystemExit(f"missing marker gen:{name} in index.html")
    return pat.sub(lambda m: m.group(1) + "\n" + block + "\n" + m.group(3), text)


def build_share_cards(hero_art, picks):
    """Preview JPEG bytes go only in the generated Worker, never in Assets or R2."""
    import base64, hashlib, tempfile
    global SHARE_HOME, SHARE_WECHAT
    if PROD:
        og_home([art for _, art in picks], MEDIA / "og" / "home.jpg")
        og_wechat_thumb(hero_art, MEDIA / "og" / "wechat-share-300.jpg")
        return
    if SITE_URL != "https://preview.itsastudio.org" or not NOINDEX:
        raise SystemExit("preview cards require the canonical noindex preview configuration")
    owners_by_slug = {}
    for row in CATALOG["works"] + CATALOG.get("lab_sources", []):
        if row["slug"] in owners_by_slug:
            raise SystemExit("duplicate work in preview card consent catalog")
        owners_by_slug[row["slug"]] = row.get("student_code")
    worker = (ROOT / "src" / "worker.js").read_text(encoding="utf-8")
    if worker.count(PREVIEW_CARD_MARKER) != 1:
        raise SystemExit("expected one preview card marker")
    cards, metadata = {}, {}
    with tempfile.TemporaryDirectory() as temp:
        home, wechat = Path(temp) / "home.jpg", Path(temp) / "wechat.jpg"
        og_home([art for _, art in picks], home)
        og_wechat_thumb(hero_art, wechat)
        for kind, path, contributors, dimensions in (
            ("home", home, picks, (1200, 630)),
            ("wechat", wechat, picks[:1], (300, 300)),
        ):
            owners = {owners_by_slug.get(slug) for slug, _ in contributors}
            if not owners or any(not student_is_granted(code) or not re.fullmatch(r"S[0-9]+", code)
                                 for code in owners):
                raise SystemExit("preview share card has a missing or ungranted contributor")
            owners = sorted(owners)
            data = path.read_bytes()
            # Bind the public path to both the bytes and their exact consent dependency set.
            digest = hashlib.sha256(json.dumps(owners).encode("ascii") + b"\0" + data).hexdigest()
            key = f"preview-share/v1/{kind}-{digest}.jpg"
            cards["/" + key] = {"owners": owners, "jpeg": base64.b64encode(data).decode("ascii")}
            metadata[key] = {"owners": owners, "w": dimensions[0], "h": dimensions[1]}
            if kind == "home":
                SHARE_HOME = key
            else:
                SHARE_WECHAT = key
    PREVIEW_CARD_OUTPUT.mkdir(exist_ok=True)
    generated = worker.replace(PREVIEW_CARD_MARKER, "const PREVIEW_CARDS = " +
                               json.dumps(cards, separators=(",", ":")) + ";")
    (PREVIEW_CARD_OUTPUT / "worker.js").write_text(generated, encoding="utf-8")
    (PREVIEW_CARD_OUTPUT / "paths.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def main():
    if not PAGES_ONLY:
        for d in ("studio", "ai"):
            if not (MEDIA / d).is_dir():
                raise SystemExit(f"media-stage/{d} is missing. It holds files that are not rebuilt from content/sources "
                                 f"(AI stills, studio photos, game art). Restore it with scripts/upload_r2_media.py --pull.")
    arts = {}
    for w in WORKS:
        arts[w["slug"]] = responsive(w)
        if not PAGES_ONLY: og_work(w, arts[w["slug"]])
    hero = LAB_HERO if LAB_HERO is not None else next(w for w in WORKS if w["slug"] == HERO)
    hero_art = lab_orig(hero) if LAB_HERO is not None else arts[HERO]
    picks = ([(HERO, hero_art)] + [(w["slug"], arts[w["slug"]]) for w in WORKS if w["slug"] != HERO])[:3]
    build_share_cards(hero_art, picks)
    for i, w in enumerate(WORKS):
        d = SITE / "work" / w["slug"]; d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(work_page(w, i), encoding="utf-8")
    prune("work", {w["slug"] for w in WORKS})
    live = {w["slug"] for w in WORKS}
    for f in (MEDIA / "works").glob("*"):
        # Full-resolution sources live in content/sources/, never in site/
        if "-source." in f.name:
            f.unlink()
            continue
        prefix = f.name.rsplit(".", 1)[0].rsplit("-", 1)[0]
        if prefix not in live:
            f.unlink()
    for f in (MEDIA / "og").glob("*.jpg"):
        if f.stem not in {"home", "wechat-share-300"} and not f.stem.startswith("remix-") and f.stem not in live:
            f.unlink()
    names = set()
    for w in granted_lab_works():
        orig = hero_art if w is LAB_HERO else lab_orig(w)
        for r in w["remixes"]:
            names.add(r["name"])
            if not PAGES_ONLY: og_remix(w, r, orig)
            d = SITE / "remix" / r["name"]; d.mkdir(parents=True, exist_ok=True)
            (d / "index.html").write_text(remix_page(w, r, w["remixes"]), encoding="utf-8")
    prune("remix", names)
    prune_ungranted_lab_assets(names)
    write_game()
    by_student = {}
    for w in WORKS:
        code, _ = catalog_meta(w)
        by_student.setdefault(code, []).append(w)
    student_keep = set()
    for st in CATALOG["students"]:
        code = st["code"]
        items = by_student.get(code, [])
        if not items:
            continue
        student_keep.add(code)
        d = SITE / "student" / code; d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(catalog_list_page(
            "student", code, f"Student {code}", f"学生 {code}",
            f"Works tagged with placeholder code {code}. We do not yet know which child this is. Shared with parent consent.",
            f"编号 {code} 是占位编号，我们还不知道对应哪位学生。作品经家长同意分享。",
            items), encoding="utf-8")
    prune("student", student_keep)
    class_keep = set()
    for cl in CATALOG["classes"]:
        items = [w for w in WORKS if catalog_meta(w)[1] == cl["slug"]]
        if not items:
            continue
        class_keep.add(cl["slug"])
        d = SITE / "class" / cl["slug"]; d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(catalog_list_page(
            "class", cl["slug"], cl["name_en"] + " class", cl["name_zh"],
            cl["schedule_text"] or "Class details to be assigned.",
            "班级信息待补充。作品经家长同意分享。",
            items), encoding="utf-8")
    prune("class", class_keep)
    idx = SITE / "index.html"; text = idx.read_text(encoding="utf-8")
    home_meta = og_meta(f"{STUDIO_EN} / {STUDIO_ZH} · Kids' art classes in Bothell, WA",
                        "Kids' art classes in Bothell, WA: ages 4-6, 7-10 and 11+, in small groups. See the student portfolio and ask about classes on WeChat.",
                        f"{SITE_URL}/", f"{SITE_URL}/{SHARE_HOME}", f"{STUDIO_EN} · Bothell, with three framed student paintings")
    text = inject(text, "og", home_meta)
    gp = SITE / "game" / "index.html"
    if not PROD:
        game_meta = og_meta("Materials Cabinet / 材料盲盒 · It is a studio",
                            "Open a material packet, make a paper collage, and save it as a PNG. No sign-up or uploads.",
                            f"{SITE_URL}/game/", f"{SITE_URL}/{SHARE_HOME}", f"{STUDIO_EN} · Bothell")
        game = inject(gp.read_text(encoding="utf-8"), "og", game_meta)
        gp.write_text(inject(game, "wechat", wechat_thumb("../")), encoding="utf-8")
    elif source_is_granted((CATALOG.get("game") or {}).get("from")):
        game_meta = og_meta("Find the fish among the lanterns / 灯笼里找小鱼 · It is a studio",
                            "A little tap game for kids. The hidden fish comes from a student painting; the Lumi remix is labeled AI.",
                            f"{SITE_URL}/game/", f"{SITE_URL}/{SHARE_HOME}", f"{STUDIO_EN} · Bothell")
        game = inject(gp.read_text(encoding="utf-8"), "og", game_meta)
        gp.write_text(inject(game, "wechat", wechat_thumb("../")), encoding="utf-8")
    text = inject(text, "wechat", wechat_thumb(""))
    text = inject(text, "hero", hero_block(hero, lab_source=LAB_HERO is not None))
    text = inject(text, "studio-photos", studio_photos_block())
    # include the hero work in the grid too so browse-by-student can find it
    text = inject(text, "works", "\n".join(tile(w) for w in WORKS))
    text = inject(text, "catalog", catalog_filters())
    text = inject(text, "ailab", ailab_block())
    text = inject(text, "feedback", feedback_block("home", "", only={"home", "ai-lab", "portfolio", "studio", "game", "other"}))
    idx.write_text(text, encoding="utf-8")
    print(f"built {len(WORKS)} works; hero={HERO}; SITE_URL={SITE_URL}")

if __name__ == "__main__":
    main()
