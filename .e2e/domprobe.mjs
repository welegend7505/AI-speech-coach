import { chromium } from "playwright-core";
const browser = await chromium.launch({
  executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
  headless: true,
});
const page = await (await browser.newContext({ viewport: { width: 1280, height: 900 } })).newPage();
await page.goto("http://localhost:3000/dashboard", { waitUntil: "networkidle" });
await page.waitForTimeout(4000);
const out = await page.evaluate(() => {
  const svgs = [...document.querySelectorAll("svg.recharts-surface")];
  const charts = svgs.map((s) =>
    [...s.querySelectorAll("text")].map((t) => t.textContent).filter(Boolean));
  const portal = document.querySelector("nextjs-portal");
  let badge = "none";
  if (portal && portal.shadowRoot) {
    const btns = [...portal.shadowRoot.querySelectorAll("button, [role=button]")];
    badge = `${btns.length} element(s), visible: ${btns.filter((b) => b.getBoundingClientRect().width > 0).length}`;
  }
  return { charts, badge };
});
console.log(JSON.stringify(out, null, 1));
await browser.close();
