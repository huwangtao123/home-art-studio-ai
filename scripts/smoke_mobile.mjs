// Mobile smoke check: every image on key pages renders (naturalWidth > 0) and every /media/ response is 200/206.
// Run: PLAYWRIGHT_CORE=/path/to/playwright-core node scripts/smoke_mobile.mjs [https://preview.itsastudio.org]
// Uses an installed Chrome (CHROME=/usr/bin/google-chrome). Emulates a 390x844 phone, then the WeChat in-app UA.
import { createRequire } from "node:module";
import { mkdirSync } from "node:fs";

const host = (process.argv[2] || "https://preview.itsastudio.org").replace(/\/$/, "");
const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
const IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1";
const WECHAT = IPHONE + " MicroMessenger/8.0.49(0x18003131) NetType/WIFI Language/zh_CN";
const pages = ["/", "/work/purple-cat-on-turquoise/", "/work/mid-autumn-lanterns/", "/remix/three-cats-gouache/", "/student/S01/", "/class/unassigned/", "/game/"];
const shots = process.env.SHOTS || "preview";
mkdirSync(shots, { recursive: true });

const browser = await chromium.launch({ executablePath: process.env.CHROME || "/usr/bin/google-chrome", args: ["--no-sandbox"] });
let failures = 0, images = 0, mediaOk = 0;
for (const [label, ua] of [["safari", IPHONE], ["wechat", WECHAT]]) {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, userAgent: ua });
  for (const path of pages) {
    const page = await ctx.newPage();
    const media = [];
    page.on("response", (r) => { const u = new URL(r.url()); if (u.pathname.startsWith("/media/")) media.push([u.pathname, r.status()]); });
    await page.goto(host + path, { waitUntil: "load" });
    // lazy images load as they scroll into view
    await page.evaluate(async () => {
      for (const el of document.querySelectorAll("img, video")) { el.scrollIntoView({ block: "center" }); await new Promise((r) => setTimeout(r, 60)); }
      window.scrollTo(0, 0);
    });
    await page.waitForLoadState("networkidle").catch(() => {});
    await page.waitForTimeout(400);
    const res = await page.evaluate(async () => {
      const broken = [], overflow = document.documentElement.scrollWidth > window.innerWidth + 1;
      let n = 0;
      for (const img of document.images) {
        const visible = img.offsetParent !== null || getComputedStyle(img).position === "fixed";
        if (!img.currentSrc && !img.src) continue;
        if (!visible && img.loading !== "lazy" && !img.dataset.src) continue;
        if (!img.currentSrc) continue; // data-src images the lab loads on demand
        n++;
        if (!img.complete || img.naturalWidth === 0) broken.push(img.currentSrc);
      }
      const board = document.querySelector(".board");
      let boardBg = null;
      if (board) {
        const m = /url\("?([^")]+)"?\)/.exec(getComputedStyle(board).backgroundImage);
        if (m) boardBg = await new Promise((ok) => { const i = new Image(); i.onload = () => ok(true); i.onerror = () => ok(false); i.src = m[1]; });
      }
      return { n, broken, overflow, boardBg };
    });
    const badMedia = media.filter(([, s]) => s !== 200 && s !== 206 && s !== 304);
    const ok = res.broken.length === 0 && badMedia.length === 0 && !res.overflow && (res.boardBg === null || res.boardBg === true) && res.n > 0;
    images += res.n; mediaOk += media.length - badMedia.length;
    console.log(`${ok ? "ok  " : "FAIL"} [${label}] ${path}  images=${res.n} media-requests=${media.length}${res.boardBg === null ? "" : " board-bg=" + res.boardBg}${res.overflow ? " HORIZONTAL-OVERFLOW" : ""}${res.broken.length ? " broken=" + res.broken.join(",") : ""}${badMedia.length ? " bad=" + JSON.stringify(badMedia) : ""}`);
    if (!ok) failures++;
    if (label === "safari" && ["/", "/game/"].includes(path)) await page.screenshot({ path: `${shots}/r2-iphone390-${path === "/" ? "home" : "game"}.jpg`, type: "jpeg", quality: 55 });
    await page.close();
  }
  await ctx.close();
}
await browser.close();
console.log(failures ? `FAIL: ${failures} page(s)` : `ok: mobile smoke passed (${images} images rendered, ${mediaOk} /media/ responses OK)`);
process.exit(failures ? 1 : 0);
