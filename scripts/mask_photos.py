#!/usr/bin/env python3
"""Hide identity in frontal faces of the studio photos, and write the web assets.

Reads the RAW photos (never committed; set RAW_DIR, default below) and content/face-boxes.json.
Everything runs locally (OpenCV + Pillow); no photo is sent to any outside service.

Per-face "mode" in the manifest:
  * "soft_blur" — only FRONTAL faces (both eyes visible, roughly facing the camera): a strong
    Gaussian blur over the eyes, nose and mouth, feathered at the edge so it keeps the photo's
    skin tone and lighting, with no drawn features, no flat fill, and no hard outline. Hair and
    anything that is not this face core is left alone.
  * "none" — profiles, side views, three-quarter-away, turned-away, back views, hair-only, and
    the adult partial profile: the original pixels are left untouched.
"redact" boxes (names or signatures on paintings) are filled flat with the surrounding paper tone.

Writes, for every photo:
  site/assets/studio/<slug>-<w>.webp / .jpg     (re-encoded from pixels: no EXIF)
  preview/v9-faces-<slug>-after.jpg             (review copy, < 300 KB)
  preview/v9-faces-<slug>-before.jpg            (the v8 cartoon version, never a raw face)
  preview/v9-faces-zoom-<slug>.jpg              (each soft_blur face, v8 | v9, enlarged)
  preview/v9-faces-contact-sheet.jpg            (v8 cartoon | v9, all photos)
The v8 "before" images are read from V8_FULL (full-resolution v8 renders kept outside the repo).
Needs: opencv-python-headless, numpy, Pillow.
"""
import io, json, os
from pathlib import Path
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = Path(os.environ.get("RAW_DIR", "/workspace/fm-20261204-04-art-demo/raw/incoming-2026-12-06"))
V8_FULL = Path(os.environ.get("V8_FULL", "/workspace/fm-20261204-04-art-demo/raw/work/v8-full"))
CFG = json.loads((ROOT / "content" / "face-boxes.json").read_text(encoding="utf-8"))
OUT = ROOT / "site" / "assets" / "studio"; PREV = ROOT / "preview"

def paper_patch(img, box):
    x, y, w, h = box
    H, W = img.shape[:2]
    ring_mask = np.zeros(img.shape[:2], bool)
    ring_mask[max(0, y - 14):min(H, y + h + 14), max(0, x - 14):min(W, x + w + 14)] = True
    ring_mask[y:y + h, x:x + w] = False
    img[y:y + h, x:x + w] = np.median(img[ring_mask], axis=0).astype(np.uint8)

def skin_mask(img):
    ycc = cv2.cvtColor(img, cv2.COLOR_BGR2YCrCb)
    m = ((ycc[..., 1] > 133) & (ycc[..., 1] < 182) & (ycc[..., 2] > 77) & (ycc[..., 2] < 137)).astype(np.float32)
    return cv2.GaussianBlur(m, (0, 0), 3)

def soft_blur_face(img, face):
    """Strong, feathered blur of the feature core (eyes, nose, mouth) only."""
    cx, cy, rx, ry = (int(v) for v in face["core"])
    # A little taller so the mouth is inside; keep width tight so hair is not touched.
    rx = max(8, int(round(rx * 1.02)))
    ry = max(8, int(round(ry * 1.12)))
    H, W = img.shape[:2]
    sigma = max(7.0, 0.30 * float(max(rx, ry)))
    pad = int(np.ceil(sigma * 3) + 12)
    x0, y0 = max(0, cx - rx - pad), max(0, cy - ry - pad)
    x1, y1 = min(W, cx + rx + pad), min(H, cy + ry + pad)
    crop = img[y0:y1, x0:x1]
    if crop.size == 0:
        return
    mid = cv2.GaussianBlur(crop, (0, 0), sigmaX=sigma, sigmaY=sigma)
    inner = cv2.GaussianBlur(crop, (0, 0), sigmaX=sigma * 1.7, sigmaY=sigma * 1.8)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    dn = np.sqrt(((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2)
    # Fully blurred in the feature area; long, gentle falloff so there is no blob or outline.
    a_inner = np.clip((0.82 - dn) / 0.22, 0, 1)
    a_mid = np.clip((1.18 - dn) / 0.36, 0, 1)
    sk = skin_mask(crop)
    # Always blur the inner features (eyes and lips are not always "skin" in YCrCb).
    # On the feather, only blend into nearby skin, never into hair.
    alpha = np.maximum(a_inner, a_mid * np.clip(sk * 1.35, 0, 1)).astype(np.float32)
    mixed = inner.astype(np.float32) * a_inner[..., None] + mid.astype(np.float32) * (1.0 - a_inner[..., None])
    out = mixed * alpha[..., None] + crop.astype(np.float32) * (1.0 - alpha[..., None])
    img[y0:y1, x0:x1] = np.clip(out, 0, 255).astype(np.uint8)

def render(slug):
    spec = CFG["photos"][slug]
    img = cv2.imread(str(RAW_DIR / spec["raw"]))
    if img is None:
        raise SystemExit(f"missing raw photo {RAW_DIR / spec['raw']}")
    for r in spec.get("redact", []):
        paper_patch(img, r["box"])
    for f in spec["faces"]:
        if f.get("mode") == "soft_blur":
            soft_blur_face(img, f)
    return Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))   # new image: no EXIF

def v8_before(slug):
    p = V8_FULL / f"{slug}.jpg"
    if not p.exists():
        raise SystemExit(f"missing v8 full-res review source {p} (needed so 'before' is never a raw face)")
    im = Image.open(p); im.load(); return im.convert("RGB")

def jpeg_under(im, limit, q=84):
    while True:
        b = io.BytesIO(); im.save(b, "JPEG", quality=q, optimize=True)
        if b.tell() < limit or q < 40: return b.getvalue()
        q -= 4

def label(im, text):
    d = ImageDraw.Draw(im)
    try: ft = ImageFont.truetype("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 22, index=2)
    except OSError: ft = ImageFont.load_default()
    w = int(d.textlength(text, font=ft)) + 20
    d.rectangle([8, 8, 8 + w, 42], fill=(26, 22, 18)); d.text((18, 11), text, font=ft, fill=(255, 255, 255))
    return im

def zoom_sheet(slug, before, after):
    faces = [f for f in CFG["photos"][slug]["faces"] if f.get("mode") == "soft_blur"]
    if not faces:
        return None
    cells = []
    for f in faces:
        x, y, w, h = f["box"]; p = int(max(w, h) * 0.45)
        bb = (max(0, x - p), max(0, y - p), min(after.width, x + w + p), min(after.height, y + h + p))
        pair = []
        for im in (before, after):
            c = im.crop(bb); c = c.resize((300, round(300 * c.height / c.width)), Image.LANCZOS); pair.append(c)
        cell = Image.new("RGB", (612, pair[0].height + 8), (240, 236, 226))
        cell.paste(pair[0], (4, 4)); cell.paste(pair[1], (308, 4)); cells.append(cell)
    sheet = Image.new("RGB", (612, sum(c.height for c in cells) + 50), (240, 236, 226))
    label(sheet, "v8 cartoon  |  v9 soft blur")
    y = 50
    for c in cells:
        sheet.paste(c, (0, y)); y += c.height
    return sheet

def main():
    OUT.mkdir(parents=True, exist_ok=True); PREV.mkdir(exist_ok=True)
    keep = set(CFG["photos"]); pairs = []
    for f in OUT.glob("*"):
        if f.name == "wechat-qr.jpg": continue
        if f.name.rsplit("-", 1)[0] not in keep: f.unlink()
    for slug in CFG["photos"]:
        im = render(slug); before = v8_before(slug); W, H = im.size
        for w in (640, 1200):
            w = min(w, W)
            o = im.resize((w, round(H * w / W)), Image.LANCZOS)
            o.save(OUT / f"{slug}-{w}.webp", "WEBP", quality=78, method=6)
            o.save(OUT / f"{slug}-{w}.jpg", "JPEG", quality=82, optimize=True, progressive=True)
        for tag, src in (("after", im), ("before", before)):
            r = src.copy(); r.thumbnail((1100, 1100))
            (PREV / f"v9-faces-{slug}-{tag}.jpg").write_bytes(jpeg_under(r, 290_000))
        z = zoom_sheet(slug, before, im)
        if z:
            (PREV / f"v9-faces-zoom-{slug}.jpg").write_bytes(jpeg_under(z, 290_000))
        pairs.append((before, im))
        faces = CFG["photos"][slug]["faces"]
        n = sum(1 for f in faces if f.get("mode") == "soft_blur")
        print(slug, (W, H), n, "soft_blur /", len(faces), "listed")
    cw = 470; rows = []
    for b, a in pairs:
        tb, ta = b.copy(), a.copy(); tb.thumbnail((cw, cw)); ta.thumbnail((cw, cw))
        row = Image.new("RGB", (2 * cw + 30, max(tb.height, ta.height) + 12), (240, 236, 226))
        row.paste(tb, (10, 6)); row.paste(ta, (cw + 20, 6)); rows.append(row)
    sheet = Image.new("RGB", (2 * cw + 30, sum(r.height for r in rows) + 50), (240, 236, 226))
    label(sheet, "v8 cartoon faces  |  v9 frontal soft blur only")
    y = 50
    for r in rows:
        sheet.paste(r, (0, y)); y += r.height
    (PREV / "v9-faces-contact-sheet.jpg").write_bytes(jpeg_under(sheet, 290_000))

if __name__ == "__main__":
    main()
