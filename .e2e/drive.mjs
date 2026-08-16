// Headless E2E drive of the real user journey against localhost:3000.
// Uses system Chrome + a fake mic so the Recorder is genuinely exercised.
import { chromium } from "playwright-core";
import fs from "node:fs";

const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const BASE = "http://localhost:3000";
const SHOTS = "screenshots";
fs.mkdirSync(SHOTS, { recursive: true });

const consoleErrors = [];
const browser = await chromium.launch({
  executablePath: CHROME,
  headless: true,
  args: [
    "--use-fake-device-for-media-stream",  // fake microphone
    "--use-fake-ui-for-media-stream",      // auto-grant permission
    "--autoplay-policy=no-user-gesture-required",
  ],
});
const page = await (await browser.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
page.on("console", (m) => m.type() === "error" && consoleErrors.push(m.text()));
page.on("pageerror", (e) => consoleErrors.push(String(e)));

const shot = async (name) => page.screenshot({ path: `${SHOTS}/${name}.png`, fullPage: true });
const log = (s) => console.log("  " + s);

// ---------- 1. landing ----------
await page.goto(BASE, { waitUntil: "networkidle" });
await page.waitForTimeout(1500);
await shot("01-landing");
log("landing: " + (await page.title()));

// ---------- 2. practice page (dev mode: straight in) ----------
await page.goto(BASE + "/practice", { waitUntil: "networkidle" });
await page.waitForSelector("text=Practice a speech", { timeout: 20000 });
await shot("02-practice-idle");
log("practice idle renders");

// ---------- 3. record with the fake mic ----------
await page.click('button[aria-label="Start recording"]');
await page.waitForSelector("text=Stop recording", { timeout: 10000 });
await page.waitForTimeout(3000); // let ~3s "speech" accumulate
await shot("03-practice-recording");
await page.click("text=Stop recording");
await page.waitForSelector("text=Use this recording", { timeout: 10000 });
await shot("04-practice-reviewing");
log("recorded + reviewing (fake mic)");

await page.click("text=Use this recording");
// either results render, or the friendly no-speech warn state
await Promise.race([
  page.waitForSelector("text=Your coach says", { timeout: 120000 }),
  page.waitForSelector("text=try that again", { timeout: 120000 }),
  page.waitForSelector("text=Nice work", { timeout: 120000 }),
]);
await shot("05-practice-result");
const hasResults = await page.locator("text=Your coach says").count() > 0;
const hasWarn = await page.locator("text=try that again").count() > 0;
log("after analyze: results=" + hasResults + " noSpeechWarn=" + hasWarn);

// ---------- 4. pronunciation: word -> breakdown -> 3 attempts ----------
await page.goto(BASE + "/pronunciation", { waitUntil: "networkidle" });
await page.waitForSelector("text=Practice a word", { timeout: 20000 });
await page.click('button:has-text("schedule")');
await page.waitForSelector("text=syllables", { timeout: 30000 });
await shot("06-pron-word");
log("word picked, breakdown shown");

for (let i = 1; i <= 3; i++) {
  await page.click('button[aria-label="Start recording"]');
  await page.waitForSelector("text=Stop recording", { timeout: 10000 });
  await page.waitForTimeout(1500);
  await page.click("text=Stop recording");
  await page.waitForSelector("text=Use this recording", { timeout: 10000 });
  await page.click("text=Use this recording");
  await page.waitForTimeout(25000); // whisper round-trip per attempt
  await shot(`07-pron-attempt-${i}`);
  const mastered = await page.locator("text=Mastered!").count() > 0;
  const escalated = await page.locator("text=slow it down").count() > 0;
  const gentle = await page.locator("text=Not quite").count() > 0;
  log(`attempt ${i}: mastered=${mastered} escalated=${escalated} gentle=${gentle}`);
  if (mastered) break;
}

// ---------- 5. dashboard ----------
await page.goto(BASE + "/dashboard", { waitUntil: "networkidle" });
await page.waitForTimeout(3500); // fetches + chart animation
await shot("08-dashboard");
const chartCount = await page.locator("svg.recharts-surface").count();
log("dashboard renders, recharts SVGs: " + chartCount);

// ---------- 6. mobile pass ----------
await page.setViewportSize({ width: 390, height: 844 });
await page.goto(BASE + "/practice", { waitUntil: "networkidle" });
await page.waitForTimeout(1500);
await shot("09-practice-mobile");
await page.goto(BASE + "/dashboard", { waitUntil: "networkidle" });
await page.waitForTimeout(2500);
await shot("10-dashboard-mobile");
log("mobile screenshots taken");

await browser.close();
console.log("\nconsole errors captured: " + (consoleErrors.length ?
  "\n  - " + consoleErrors.slice(0, 10).join("\n  - ") : "none"));
