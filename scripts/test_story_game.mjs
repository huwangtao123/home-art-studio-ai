// Start the built preview locally before running this test (see docs/CONTEXT.md).
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";
const {chromium} = createRequire(import.meta.url)(process.env.PLAYWRIGHT_CORE || "playwright-core");
const host = new URL(process.argv[2] || "http://127.0.0.1:8765").origin;
const browser = await chromium.launch(process.env.CHROME ? {executablePath:process.env.CHROME,args:["--no-sandbox"]} : {});
try {
  for (const width of [320,390,1280]) {
    const touch = width < 500;
    const context = await browser.newContext({viewport:{width,height:860},isMobile:touch,hasTouch:touch,acceptDownloads:true,
      userAgent:width===390 ? "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148 MicroMessenger/8.0.49" : undefined});
    const page = await context.newPage();
    const errors=[], foreign=[], direct=[], csp=[];
    page.on("request", r=>{if(!r.url().startsWith(host+"/")) foreign.push(r.url()); if(["fetch","xhr"].includes(r.resourceType())) direct.push(r.url());});
    page.on("pageerror",e=>errors.push(String(e)));
    page.on("console",m=>{if(m.type()==="error" && /Content Security Policy/.test(m.text())) csp.push(m.text());});
    if (/^http:\/\/(127\.0\.0\.1|localhost)/.test(host)) await page.route("**/preview-share/**",r=>r.fulfill({status:404}));
    await page.goto(host+"/");
    await page.getByRole("link",{name:/Open Materials Cabinet|打开「材料盲盒」/}).click();
    assert.equal(new URL(page.url()).pathname,"/game/");
    foreign.length=0; direct.length=0; // the gallery page is outside the standalone game boundary
    assert.match(await page.locator("h1").innerText(),/材料盲盒.*Materials Cabinet/s);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
    const choose = async id=>{const e=page.locator("#"+id);if(touch) await e.tap();else{await e.focus();await page.keyboard.press("Enter");}};
    const board=page.locator("#canvas"), marks=board.locator("[data-piece]"), proof=board.locator("[data-proof]");
    await choose("open-box");
    assert.equal(await page.locator("#material-tray button").count(),4);
    if(touch) await board.tap({position:{x:90,y:70}});else await page.keyboard.press("Enter");
    assert.equal(await marks.count(),1);
    await choose("fold");
    assert.equal(await proof.count(),1);
    const before=await proof.innerHTML();
    await choose("fold-right");
    assert.notEqual(await proof.innerHTML(),before);
    await choose("ink");
    assert.equal(await page.locator("#ink").getAttribute("aria-pressed"),"true");
    if(touch) await choose("lift");else await page.keyboard.press("Escape");
    assert.equal(await proof.count(),0); assert.equal(await marks.count(),1);
    await choose("fold"); await choose("press");
    assert.equal(await proof.count(),0); assert.equal(await marks.count(),2);
    assert.match(await marks.nth(1).getAttribute("transform"),/scale\(-/);
    await choose("undo"); assert.equal(await marks.count(),1);
    await choose("fold"); await choose("press"); await choose("frame");
    const download=page.waitForEvent("download",{timeout:8000});
    await choose("save");
    const file=await download;
    const png=await readFile(await file.path());
    assert.equal(file.suggestedFilename(),"paper-collage.png");
    assert.equal(png.subarray(1,4).toString(),"PNG");
    assert.deepEqual([png.readUInt32BE(16),png.readUInt32BE(20)],[1600,1200]);
    assert.deepEqual([errors,foreign,direct,csp],[[],[],[],[]]);
    await page.getByRole("link",{name:/Back to studio/}).click();
    assert.equal(new URL(page.url()).pathname,"/");
    await context.close();
    console.log(`ok ${width}px: homepage entry, fold proof, light ink, undo, local PNG and return`);
  }
} finally { await browser.close(); }
