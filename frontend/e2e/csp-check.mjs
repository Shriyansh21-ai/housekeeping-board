// Loads the three product routes in a real browser against the single-origin
// production build and fails if ANY Content-Security-Policy violation fires or
// any console error / page error occurs. Run against a running server:
//   E2E_BASE_URL=http://127.0.0.1:8000 node e2e/csp-check.mjs
import { chromium } from "@playwright/test";

const BASE = process.env.E2E_BASE_URL || "http://127.0.0.1:8000";
const ROUTES = ["/", "/requests", "/guest?room=103"];

const violations = [];

async function check() {
  const browser = await chromium.launch();
  const context = await browser.newContext({ viewport: { width: 375, height: 812 } });

  for (const route of ROUTES) {
    const page = await context.newPage();
    page.on("console", (msg) => {
      if (msg.type() === "error") violations.push(`${route}: console.error ${msg.text()}`);
    });
    page.on("pageerror", (err) => violations.push(`${route}: pageerror ${err.message}`));
    // The definitive CSP signal: the browser fires this event on any violation.
    await page.addInitScript(() => {
      document.addEventListener("securitypolicyviolation", (e) => {
        // eslint-disable-next-line no-console
        console.error(
          `CSP_VIOLATION directive=${e.violatedDirective} blocked=${e.blockedURI}`,
        );
      });
    });
    await page.goto(BASE + route, { waitUntil: "networkidle" });
    await page.waitForTimeout(800);
    await page.close();
  }

  await browser.close();
}

check().then(() => {
  const cspViolations = violations.filter((v) => v.includes("CSP_VIOLATION"));
  console.log(`\nRoutes checked: ${ROUTES.join(", ")}`);
  if (violations.length === 0) {
    console.log("PASS — zero console errors and zero CSP violations.");
    process.exit(0);
  }
  console.log(`FAIL — ${violations.length} issue(s), ${cspViolations.length} CSP:`);
  for (const v of violations) console.log("  - " + v);
  process.exit(1);
});
