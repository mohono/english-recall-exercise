// Run with Node, Playwright and its Chromium installed. No server, personal stars or audio files needed.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const path = require("node:path");

const lesson = "teded/073-Microphone";
const prompt = {
  fa: "چه چیزی باعث بازخورد می‌شود؟", en: "What causes feedback?", ipa: "wʌt",
  words: [{ w: "feedback", fa: "بازخورد", ipa: "ˈfiːdbæk", m: "a sound", more: "audio feedback" }],
};
const items = [prompt, { fa: "دوباره گوش بده.", en: "Listen again." }];
const title = "ویدیوی ۷۳ — Microphone";
const index = [{ id: "teded", title: "TED-Ed", items: [{ id: lesson, title, units: items.length }] }];
const hash = createHash("sha1").update(prompt.fa).digest("hex").slice(0, 12);
const stars = [{ id: lesson + "|" + prompt.en, path: lesson, title, unit: prompt }];

async function test(browser, mobile) {
  const page = await browser.newPage({
    viewport: mobile ? { width: 390, height: 844 } : { width: 1366, height: 768 },
    hasTouch: mobile, isMobile: mobile, serviceWorkers: "block",
  });
  page.setDefaultTimeout(5000);
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.route("**/*", route => {
    const url = new URL(route.request().url()), file = url.pathname;
    if (file.startsWith("/app/")) {
      return route.fulfill({ path: path.join(__dirname, "..", file === "/app/" ? "app/index.html" : file) });
    }
    if (file === "/data/index.json") return route.fulfill({ json: index });
    if (file === "/data/" + lesson + ".js") return route.fulfill({
      contentType: "application/javascript", body: "DRILL(" + JSON.stringify({ title, items, storeKey: "test" }) + ")",
    });
    if (file === "/api/audio" && url.searchParams.get("d") === lesson) return route.fulfill({ json: { clips: { [hash]: 1 } } });
    if (file === "/api/stars") return route.fulfill({ json: stars });
    return route.abort();
  });
  await page.addInitScript(() => {
    window.said = [];
    speechSynthesis.speak = u => {
      said.push([u.text, u.rate]);
      u.onstart?.({});
      setTimeout(() => u.onend?.({}), 50);
    };
    window.Audio = class {
      constructor(url) { this.url = url; window.clip = this; }
      play() { this.paused = false; return Promise.resolve(); }
      pause() { this.paused = true; }
    };
  });

  const frame = page.frameLocator("#lesson");
  const press = key => page.keyboard.press(key);
  const ready = () => page.waitForFunction(() => document.querySelector("#boot.done") && F?.win.hasFa(0));
  await page.goto("https://recall.test/app/#" + lesson);
  await ready();
  assert.equal(await frame.locator(".prompt").isVisible(), true);
  assert.equal(await frame.locator(".prompt button").count(), 0);
  assert.equal(await frame.locator("textarea").isVisible(), false);
  assert.equal(await frame.locator(".reveal").isVisible(), false);
  const words = frame.locator(".en-box [data-note=words]");
  assert.equal(await words.isVisible(), false);
  await press("2");
  assert.deepEqual(await page.evaluate(() => said), []);
  await page.click("#moreBtn");
  await page.selectOption("#persianRate", "0.85");
  await page.selectOption("#rate", "1.1");
  await page.check("#typingSetting");
  await page.click("#moreBtn");
  await frame.locator("textarea").fill("My answer");
  await page.click(mobile ? "#moreBtn" : "#bar > .views [data-cmd=transcript]");
  if (mobile) await page.click("#more [data-cmd=transcript]");
  assert.equal(await frame.locator(".s:visible").count(), 2);
  assert.equal(await frame.locator(".acts .say").count(), 0);
  assert.equal(await frame.locator("textarea").inputValue(), "My answer");
  await press("m");
  await page.click("[data-cmd=step]");
  assert.equal(await frame.locator(".tried").innerText(), "My answer");
  await page.waitForFunction(() => said.length === 1);
  assert.equal(await page.evaluate(() => said[0][0]), prompt.en);
  assert.equal(await page.evaluate(() => said[0][1].toFixed(1)), "1.1");
  assert.equal(await frame.locator(".definition").isVisible(), false);
  assert.equal(await words.locator(".wfa").isVisible(), true);
  assert.equal(await words.locator(".wfa").innerText(), prompt.words[0].fa);
  const wordSpeaker = words.locator(".wentry .say");
  assert((await wordSpeaker.boundingBox()).height >= 44);
  await wordSpeaker.click();
  assert.equal(await page.evaluate(() => said.at(-1)[0]), prompt.words[0].w);
  await frame.locator(".en-box .ipa-btn").click();
  assert.equal(await frame.locator("#sentence-ipa").isVisible(), true);

  await page.click("[data-cmd=again]");
  await page.waitForFunction(() => F.win.isFaPlaying() && !shown());
  assert.equal(await words.isVisible(), false);
  assert.equal(await frame.locator("textarea").inputValue(), "");
  assert.equal(await page.evaluate(() => F.win.clip.playbackRate), 0.85);
  await press("1");
  assert.equal(await page.evaluate(() => F.win.isFaPlaying()), false);
  await press("1");
  assert(await page.evaluate(() => F.win.isFaPlaying()));
  await press("p");
  await press("p");
  await page.evaluate(() => { window.pausedClip = F.win.clip; });
  assert(await page.evaluate(() => pausedClip.paused));
  await press("p");
  assert(await page.evaluate(() => F.win.clip === pausedClip && !pausedClip.paused));
  await press("Space");
  await page.waitForFunction(() => practiceLeft > 0);
  await frame.locator(".wentry summary").click();
  await page.waitForFunction(() => holding() === "notes");
  const practice = await page.evaluate(() => practiceLeft);
  await page.waitForTimeout(300);
  assert.equal(await page.evaluate(() => practiceLeft), practice);
  assert.equal(await frame.locator(".wx").isVisible(), true);
  await frame.locator(".wentry summary").click();
  await page.waitForFunction(time => practiceLeft < time, practice);
  await press("r");
  assert(await page.evaluate(() => active() === 0 && !shown() && auto && !practiceLeft));
  await press("Escape");

  await page.click("#sideBtn");
  await page.fill("#lessonSearch", "۷۳ microphone");
  assert.equal(await page.locator(".item:visible").count(), 1);
  await page.fill("#lessonSearch", "starred");
  await press("Enter");
  await page.waitForFunction(() => F?.path === "starred/all" && F.win.isFaPlaying());
  assert((await page.evaluate(() => F.win.clip.url)).includes(lesson + "/" + hash + ".m4a"));
  await page.reload();
  await ready();
  await page.click("#moreBtn");
  assert.equal(await page.inputValue("#persianRate"), "0.85");
  assert.equal(await page.inputValue("#rate"), "1.1");
  assert.deepEqual(errors, []);
  await page.close();
}

(async () => {
  const browser = await chromium.launch();
  try {
    await test(browser, false);
    await test(browser, true);
    console.log("Desktop and mobile recall checks passed");
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
