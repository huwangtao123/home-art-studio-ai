// Start a local, built preview server. Run: CHROME=/usr/bin/chromium
// PLAYWRIGHT_CORE=playwright node scripts/test_story_game.mjs http://127.0.0.1:8765
import assert from "node:assert/strict";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");
const host = new URL(process.argv[2] || "http://127.0.0.1:8765").origin;
const wechat = "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 MicroMessenger/8.0.49";
const local = /^https?:\/\/(127\.0\.0\.1|localhost)(?::|$)/.test(host);
const executablePath = process.env.CHROME;
const browser = await chromium.launch(executablePath ? { executablePath, args:["--no-sandbox"] } : {});
try {
  for (const width of [320, 390, 1280]) {
    const touch = width < 500;
    const ctx = await browser.newContext({ viewport:{ width, height: 860 }, isMobile:touch, hasTouch:touch,
      userAgent: width === 390 ? wechat : undefined, reducedMotion:"reduce" });
    const page = await ctx.newPage();
    const foreign = [], errors = [];
    page.on("request", r => { if (!r.url().startsWith(host+"/")) foreign.push(r.url()); });
    page.on("pageerror", e => errors.push(String(e)));
    // The local static server cannot serve Worker-only cards; the game is independent.
    if (local) await page.route("**/preview-share/**", r => r.fulfill({ status:404 }));
    const response = await page.goto(host+"/game/?lang=en");
    assert.equal(response.status(), 200);
    assert.match(await page.locator("h1").textContent(), /The Cat’s Next Scene/);
    assert.equal(await page.locator(".story-pick").count(), 3);
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const pick = page.getByRole("button",{ name:"Cloud cat", exact:true });
    const original = await page.locator("#story-stage").innerHTML();
    if (touch) await pick.tap(); else { await pick.focus(); await page.keyboard.press("Enter"); }
    assert.notEqual(await page.locator("#story-stage").innerHTML(),original);
    assert.equal(await page.locator(":focus").getAttribute("id"),"story-prompt");
    await page.getByRole("button",{name:"Paper ocean",exact:true}).click();
    await page.getByRole("button",{name:"A runaway balloon",exact:true}).click();
    const next = page.getByRole("button",{name:"Next scene"});
    assert.equal(await page.locator("#story-prompt").textContent(),"Scene 1 of 3");
    await next.click();
    assert.match(await page.locator("#story-caption").textContent(),/runaway balloon/);
    const scene2 = await page.locator("#story-stage").innerHTML();
    await next.click();
    assert.notEqual(await page.locator("#story-stage").innerHTML(),scene2);
    assert.match(await page.locator("#story-caption").textContent(),/paper boat/);
    await next.click();
    assert.match(await page.locator("#story-prompt").textContent(),/Movies made: 1/);
    await page.getByRole("button",{name:"Switch to Chinese"}).click();
    assert.equal(await page.locator("html").getAttribute("lang"),"zh-Hans");
    await page.getByRole("button",{name:"换个惊喜"}).click();
    await page.getByRole("button",{name:"一扇小门",exact:true}).click();
    for (let i=0; i<3; i++) await page.getByRole("button",{name:"下一幕"}).click();
    assert.match(await page.locator("#story-caption").textContent(),/纸片鱼/);
    assert.match(await page.locator("#story-prompt").textContent(),/2 部/);
    assert.deepEqual(errors,[]);
    if (local) assert.deepEqual(foreign,[]);
    await page.getByRole("link",{name:/返回画室/}).click();
    assert.equal(new URL(page.url()).pathname,"/");
    await ctx.close();
    console.log(`ok ${width}px: distinct films, touch/keyboard, bilingual, manual reduced motion, return to studio`);
  }
  const page=await browser.newPage();
  await page.goto(host+"/game/?lang=en");
  for (const name of ["Calico","Moon garden","A lost star"]) await page.getByRole("button",{name,exact:true}).click();
  await page.getByRole("heading",{name:/Movies made: 1/}).waitFor({timeout:12000});
  console.log("ok standard motion: movie advances and completes automatically");
} finally {
  await browser.close();
}
