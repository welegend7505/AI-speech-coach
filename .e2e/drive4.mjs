// E2E drive v4 - verify the hang fixes: cancel path + full happy path.
import { chromium } from "playwright-core";

const browser = await chromium.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
  args: [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
    "--use-file-for-fake-audio-capture=C:/Users/weleg/speech_coach/test_sample_3.wav",
    "--autoplay-policy=no-user-gesture-required",
    "--loop-for-fake-audio-capture",
  ],
});
const page = await (await browser.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
const errors = [];
page.on("pageerror", (e) => errors.push(String(e)));

// ---- 1. start an analysis, then cancel it via Start over ----
await page.goto("http://localhost:3000/practice", { waitUntil: "networkidle" });
await page.waitForSelector("text=Ready to record", { timeout: 30000 });
await page.click('button[aria-label="Start recording"]');
await page.waitForSelector('button[aria-label="Stop and analyze"]', { timeout: 10000 });
await page.waitForTimeout(8000);
await page.click('button[aria-label="Stop and analyze"]');
await page.waitForSelector("text=Analyzing your speech", { timeout: 15000 });
await page.waitForTimeout(3000); // let it get mid-flight
await page.click("text=Start over");
await page.waitForSelector("text=Ready to record", { timeout: 10000 });
console.log("CANCEL: back at recorder within seconds of Start over ✓");

// ---- 2. full happy path with real speech ----
await page.click('button[aria-label="Start recording"]');
await page.waitForSelector('button[aria-label="Stop and analyze"]', { timeout: 10000 });
await page.waitForTimeout(25000);
await page.click('button[aria-label="Stop and analyze"]');
await page.waitForSelector("text=Your coach says", { timeout: 120000 });
await page.screenshot({ path: "screenshots/18-final-happy-path.png", fullPage: true });
console.log("HAPPY PATH: real speech -> results rendered ✓");

const text = await page.evaluate(() => document.body.innerText);
console.log("results contains Practice again:", text.includes("Practice again"));
console.log("page errors:", errors.length ? errors : "none");
await browser.close();
