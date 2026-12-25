#!/usr/bin/env python3
"""Burn the AI label into the AI lab images and build the short clip.

Sources: the Grok Imagine outputs (made only from the redacted paintings, never from photos), kept outside the
repo in AI_SRC (default below). Every output carries the burned-in label
  "AI remix of a student painting / 学生作品的 AI 再创作".
Writes media-stage/ai/<name>.jpg (full), <name>-640.{webp,jpg}, and the clip hood-cat-clip.mp4 + poster.
"""
import json, os, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
AI_SRC = Path(os.environ.get("AI_SRC", "/workspace/fm-20261204-04-art-demo/raw/work/ai-v8"))
OUT = ROOT / "media-stage" / "ai"
LAB = json.loads((ROOT / "content" / "ai-lab.json").read_text(encoding="utf-8"))
LABEL = "AI remix of a student painting / 学生作品的 AI 再创作"
ORIG_LABEL = "Student painting · 学生原作 (not AI)"
BOLD = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"

def band(im, text, dark=(26, 22, 18)):
    im = im.convert("RGB"); W, H = im.size
    bh = max(40, round(W * 0.06)); size = round(bh * 0.46)
    d = ImageDraw.Draw(im, "RGBA")
    ft = ImageFont.truetype(BOLD, size, index=2)
    while d.textlength(text, font=ft) > W - 2 * bh * 0.4 and size > 12:
        size -= 1; ft = ImageFont.truetype(BOLD, size, index=2)
    d.rectangle([0, H - bh, W, H], fill=dark + (214,))
    tw = d.textlength(text, font=ft)
    d.text(((W - tw) / 2, H - bh + (bh - size) / 2 - size * 0.12), text, font=ft, fill=(255, 255, 255))
    return im

def write(im, name):
    OUT.mkdir(parents=True, exist_ok=True)
    im.save(OUT / f"{name}.jpg", "JPEG", quality=82, optimize=True, progressive=True)
    s = im.copy(); s.thumbnail((640, 640), Image.LANCZOS)
    s.save(OUT / f"{name}-640.webp", "WEBP", quality=76, method=6)
    s.save(OUT / f"{name}-640.jpg", "JPEG", quality=80, optimize=True, progressive=True)

def fit(im, W, H, bg):
    c = Image.new("RGB", (W, H), bg); a = im.copy(); a.thumbnail((W, H), Image.LANCZOS)
    c.paste(a, ((W - a.width) // 2, (H - a.height) // 2)); return c

def clip(spec):
    W, H, fps = 1280, 720, 24; hold, fade = 1.7, 0.5
    shots = []
    for s in spec["shots"]:
        src = ROOT / s["src"] if s["src"].startswith(("site/", "content/")) else AI_SRC / s["src"]
        im = Image.open(src).convert("RGB")
        shots.append((fit(im, W, H, tuple(spec["bg"])), ORIG_LABEL if s.get("original") else LABEL))
    out = OUT / spec["file"]
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                          "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "30", "-preset", "slow", "-movflags", "+faststart", "-an", str(out)],
                         stdin=subprocess.PIPE)
    n = len(shots)
    for i, (s, lab) in enumerate(shots):
        still = band(s, lab).tobytes()
        for f in range(int(hold * fps)):
            p.stdin.write(still)
        if i < n - 1:
            nxt, nlab = shots[i + 1]
            for f in range(int(fade * fps)):
                t = (f + 1) / (fade * fps)            # the label switches cleanly at the midpoint, never overlaps
                p.stdin.write(band(Image.blend(s, nxt, t), nlab if t >= 0.5 else lab).tobytes())
    p.stdin.close(); p.wait()
    band(*shots[1]).save(OUT / spec["poster"], "JPEG", quality=80, optimize=True)

def main():
    for w in LAB["works"]:
        for r in w["remixes"]:
            write(band(Image.open(AI_SRC / r["src"]), LABEL), r["name"])
    c = LAB["character"]; write(band(Image.open(AI_SRC / c["src"]), LABEL), c["name"])
    clip(LAB["clip"])
    print("labelled", sum(len(w["remixes"]) for w in LAB["works"]) + 1, "images; clip", (OUT / LAB["clip"]["file"]).stat().st_size, "bytes")

if __name__ == "__main__":
    main()
