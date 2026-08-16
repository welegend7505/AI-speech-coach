// E2E drive v3 - prove the studio Results view with REAL speech:
// Chrome's fake mic plays test_sample_3.wav, so /analyze returns a real 200.
import { chromium } from "playwright-core";

const browser = await chromium.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
  args: [
    "--use-fake-device-for-media-stream",
    "--use-fake-ui-for-media-stream",
    "--use-file-for-fake-audio-capture=C:/Users/weleg/speech_coach/test_sample_3.wav",
    "--autoplay-policy=no-user-gesture-required",
    "--loop-for-fake-audio-capture",  // keep speech flowing the whole take
  ],
});
const page = await (await browser.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
const consoleErrors = [];
page.on("console", (m) => m.type() === "error" && consoleErrors.push(m.text()));
page.on("pageerror", (e) => consoleErrors.push(String(e)));

await page.goto("http://localhost:3000/practice", { waitUntil: "networkidle" });
await page.waitForSelector("text=Ready to record", { timeout: 30000 });
await page.click('button[aria-label="Start recording"]');
await page.waitForSelector('button[aria-label="Stop and analyze"]', { timeout: 10000 });
await page.waitForTimeout(20000); // ~20s of the real speech through the mic
await page.screenshot({ path: "screenshots/16-studio-recording-real.png" });
await page.click('button[aria-label="Stop and analyze"]');
await page.waitForSelector("text=Your coach says", { timeout: 120000 });
await page.screenshot({ path: "screenshots/17-studio-results-real.png", fullPage: true });

const got = await page.evaluate(() => ({
  score: document.body.innerText.match(/(\d+)\nconfidence/)?.[1],
  feedback: document.body.innerText.includes("Your coach says"),
  practiceAgain: document.body.innerText.includes("Practice again"),
}));
console.log("results view:", JSON.stringify(got));
console.log("console errors:", consoleErrors.length ? consoleErrors.slice(0, 5) : "none");
await browser.close();
