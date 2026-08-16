// E2E drive v2 - adapted to the Vocalis studio practice page.
import { chromium } from "playwright-core";
import fs from "node:fs";

const CHROME = "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe";
const BASE = "http://localhost:3000";
fs.mkdirSync("screenshots", { recursive: true });

const consoleErrors = [];
const browser = await chromium.launch({
  executablePath: CHROME, headless: true,
  args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
         "--autoplay-policy=no-user-gesture-required"],
});
const page = await (await browser.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
page.on("console", (m) => m.type() === "error" && consoleErrors.push(m.text()));
page.on("pageerror", (e) => consoleErrors.push(String(e)));
const log = (s) => console.log("  " + s);

// ---------- practice (new studio flow) ----------
await page.goto(BASE + "/practice", { waitUntil: "networkidle" });
await page.waitForSelector("text=Ready to record", { timeout: 30000 });
await page.screenshot({ path: "screenshots/11-studio-idle.png" });
await page.click('button[aria-label="Start recording"]');
await page.waitForSelector('button[aria-label="Stop and analyze"]', { timeout: 10000 });
await page.waitForTimeout(3000);
await page.screenshot({ path: "screenshots/12-studio-recording.png" });
log("studio: recording with live waveform");
await page.click('button[aria-label="Stop and analyze"]');
await page.waitForSelector("text=Analyzing your speech", { timeout: 15000 })
  .then(() => log("studio: processing state rendered")).catch(() => log("studio: (fast path, processing skipped)"));
await page.screenshot({ path: "screenshots/13-studio-processing.png" });
await Promise.race([
  page.waitForSelector("text=Your coach says", { timeout: 120000 }),
  page.waitForSelector("text=try that again", { timeout: 120000 }),
  page.waitForSelector("text=didn't go through", { timeout: 120000 }),
]);
await page.screenshot({ path: "screenshots/14-studio-result.png", fullPage: true });
const results = await page.locator("text=Your coach says").count() > 0;
const noSpeech = await page.locator("text=try that again").count() > 0;
log(`studio: after analyze results=${results} noSpeechWarn=${noSpeech}`);

// ---------- dashboard: chart tick labels straight from the DOM ----------
await page.goto(BASE + "/dashboard", { waitUntil: "networkidle" });
await page.waitForTimeout(3500);
const ticks = await page.evaluate(() =>
  [...document.querySelectorAll(".recharts-yAxis .recharts-cartesian-axis-tick text")].map((t) => t.textContent));
await page.screenshot({ path: "screenshots/15-dashboard-final.png", fullPage: true });
const devBadge = await page.evaluate(() =>
  document.body.innerHTML.includes("nextjs-portal"));
log("dashboard y-axis ticks: " + JSON.stringify([...new Set(ticks)]));
log("decimals on ticks: " + ticks.some((t) => t.includes(".")));
log("nextjs dev badge present: " + devBadge);

await browser.close();
console.log("\nconsole errors: " + (consoleErrors.length ? "\n  - " + consoleErrors.slice(0, 8).join("\n  - ") : "none"));
