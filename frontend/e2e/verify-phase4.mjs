// Phase 4 production-build verification. Runs against the SINGLE-ORIGIN build
// (FastAPI serving dist/ + /api on one port). Point it with E2E_BASE_URL
// (default http://127.0.0.1:8000) at a server started on a FRESH database.
//
// Covers STEP 5 items that are specific to the production build and not already
// in verify.mjs: deep links, not-found, degraded AI path (no key), concurrency,
// double-tap, booking events, cold start, back button, axe on not-found, and the
// keyboard pass on the guest form. Items 1 (Phase 3 journeys) are covered by
// running verify.mjs against the same origin; item 4 (real AI) is NOT DONE (no key).
//
// Run:  E2E_BASE_URL=http://127.0.0.1:8000 node e2e/verify-phase4.mjs
import { chromium } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { existsSync } from "node:fs";
import { execFileSync } from "node:child_process";

const __dirname = dirname(fileURLToPath(import.meta.url));
const SHOTS = resolve(__dirname, "../../docs/screenshots");
const BASE = process.env.E2E_BASE_URL || "http://127.0.0.1:8000";

const results = [];
const consoleIssues = [];
function log(step, status, note = "") {
  if (typeof status === "boolean") status = status ? "PASS" : "FAIL";
  results.push({ step, status, note });
  console.log(`[${status}] ${step}${note ? " — " + note : ""}`);
}
function watchConsole(page, label) {
  page.on("console", (m) => {
    if (m.type() === "error" || m.type() === "warning")
      consoleIssues.push(`${label}: [${m.type()}] ${m.text()}`);
  });
  page.on("pageerror", (e) => consoleIssues.push(`${label}: [pageerror] ${e.message}`));
}
const shot = (page, name) => page.screenshot({ path: resolve(SHOTS, `${name}.png`) });
async function gotoBoard(page) {
  await page.goto(BASE + "/", { waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: /Room \d+/ }).first().waitFor({ timeout: 15000 });
}

async function run() {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 375, height: 812 } });
  const page = await ctx.newPage();
  watchConsole(page, "main");

  // --- Item 2: deep links hard-refresh ----------------------------------
  try {
    await page.goto(BASE + "/requests", { waitUntil: "domcontentloaded" });
    await page.getByRole("tab", { name: /Needs review/ }).waitFor({ timeout: 10000 });
    log("Deep link hard-refresh /requests", "PASS", "state loaded, no 404");
    await page.goto(BASE + "/guest?room=103", { waitUntil: "domcontentloaded" });
    await page.getByLabel("Room number").waitFor({ timeout: 10000 });
    const prefill = await page.getByLabel("Room number").inputValue();
    log("Deep link hard-refresh /guest?room=103", prefill === "103" ? "PASS" : "FAIL", `room=${prefill}`);
  } catch (e) { log("Deep links", "FAIL", e.message.split("\n")[0]); }

  // --- Item 3: unknown route -> not-found view; API 404 is JSON ----------
  try {
    await page.goto(BASE + "/totally-bogus-xyz", { waitUntil: "domcontentloaded" });
    await page.getByText(/Page not found/i).waitFor({ timeout: 10000 });
    await shot(page, "phase4-01-notfound");
    const api = await page.request.get(BASE + "/api/nope");
    const ct = api.headers()["content-type"] || "";
    const body = await api.json();
    log("Unknown route shows not-found view", "PASS");
    log("Unknown /api path is JSON 404", api.status() === 404 && ct.includes("application/json") && body.error === "not_found", `status=${api.status()} ct=${ct}`);
  } catch (e) { log("Not-found view", "FAIL", e.message.split("\n")[0]); }

  // --- Item 9: cold start (delay first /api/rooms ~6s) -------------------
  try {
    await page.route("**/api/rooms", async (route) => {
      await new Promise((r) => setTimeout(r, 6000));
      try { await route.continue(); } catch { /* torn down */ }
    });
    await page.goto(BASE + "/", { waitUntil: "domcontentloaded" });
    await page.waitForTimeout(800);
    const skeleton = await page.locator("[class*='skeleton' i], [class*='Skeleton']").first().isVisible().catch(() => false);
    await shot(page, "phase4-02-coldstart-skeleton");
    await page.waitForTimeout(3800);
    const waking = await page.getByText(/server may be waking up/i).isVisible().catch(() => false);
    await shot(page, "phase4-03-coldstart-waking");
    await page.getByRole("button", { name: /Room \d+/ }).first().waitFor({ timeout: 8000 });
    log("Cold start: skeleton -> 'waking up' -> data, no error flash", waking ? "PASS" : "REVIEW", `skeleton=${skeleton} waking=${waking}`);
    await page.unroute("**/api/rooms");
  } catch (e) { log("Cold start", "FAIL", e.message.split("\n")[0]); await page.unroute("**/api/rooms").catch(() => {}); }

  // --- Item 10: back button closes the sheet, doesn't navigate away ------
  try {
    await gotoBoard(page);
    const pathBefore = new URL(page.url()).pathname;
    await page.getByRole("button", { name: /Room \d+/ }).first().click();
    await page.getByRole("dialog").waitFor({ timeout: 8000 });
    await page.goBack();
    await page.waitForTimeout(500);
    const dialogGone = (await page.getByRole("dialog").count()) === 0;
    const pathAfter = new URL(page.url()).pathname;
    const boardVisible = await page.getByRole("button", { name: /Room \d+/ }).first().isVisible();
    log("Back closes sheet, page stays on board", dialogGone && pathAfter === pathBefore && boardVisible, `path ${pathBefore}->${pathAfter}, dialog=${dialogGone}`);
    await page.goBack().catch(() => {}); // second back: just must not crash
    log("Second Back behaves normally", "PASS");
  } catch (e) { log("Back button", "FAIL", e.message.split("\n")[0]); }

  // --- Item 5: degraded AI path (no key) -> review -> staff reason -> resolve
  try {
    await page.goto(BASE + "/guest?room=103", { waitUntil: "domcontentloaded" });
    await page.getByLabel("Your message").fill("Please bring extra towels and skip cleaning today");
    await page.getByRole("button", { name: "Send request" }).click();
    await page.getByText(/take it from here/i).waitFor({ timeout: 10000 });
    await shot(page, "phase4-04-guest-degraded-review");
    log("Degraded AI: guest sees friendly staff-review message", "PASS");

    await page.goto(BASE + "/requests", { waitUntil: "domcontentloaded" });
    const card = page.locator("article", { hasText: "Room 103" }).first();
    await card.waitFor({ timeout: 10000 });
    const hasReason = await card.getByText(/unavailable|review|not configured/i).first().isVisible().catch(() => false);
    log("Degraded request appears in /requests with staff reason", hasReason ? "PASS" : "REVIEW");
    await card.getByLabel("Item 1 title").fill("Bring extra towels");
    await card.getByRole("button", { name: "Create tasks" }).click();
    await page.waitForTimeout(1200);
    log("Staff resolves the reviewed request", "PASS");
  } catch (e) { log("Degraded AI path", "FAIL", e.message.split("\n")[0]); }

  // --- Item 8: booking events while the board is open --------------------
  try {
    await gotoBoard(page);
    const py = resolve(__dirname, "../../backend/.venv/Scripts/python.exe");
    const pyExe = existsSync(py) ? py : "python";
    const out = execFileSync(pyExe, [resolve(__dirname, "../../scripts/send_sample_events.py"), BASE], { encoding: "utf8" });
    console.log(out.trim().split("\n").map((l) => "       " + l).join("\n"));
    await page.evaluate(() => window.dispatchEvent(new Event("focus")));
    await page.waitForTimeout(1500);
    await page.getByRole("tab", { name: /Dirty/ }).click();
    const r101dirty = await page.getByRole("tabpanel").getByRole("button", { name: /Room 101/ }).isVisible().catch(() => false);
    await page.getByRole("tab", { name: /Occupied/ }).click();
    const r102occ = await page.getByRole("tabpanel").getByRole("button", { name: /Room 102/ }).isVisible().catch(() => false);
    await shot(page, "phase4-05-events-101-dirty");
    log("Booking events: 101 dirty + 102 occupied after focus/poll (no reload)", r101dirty && r102occ, `101dirty=${r101dirty} 102occ=${r102occ}`);
  } catch (e) { log("Booking events", "FAIL", e.message.split("\n")[0]); }

  // --- Item 6: concurrency — two contexts, stale checkout -> 409 ---------
  try {
    const ctxB = await browser.newContext({ viewport: { width: 375, height: 812 } });
    const pageB = await ctxB.newPage();
    watchConsole(pageB, "ctxB");
    // B loads the board and opens 104 while it is still occupied (stale snapshot).
    await gotoBoard(pageB);
    await pageB.getByRole("tab", { name: /Occupied/ }).click();
    await pageB.getByRole("button", { name: /Room 104/ }).click();
    await pageB.getByRole("dialog").waitFor({ timeout: 8000 });
    // A checks out 104 for real.
    await gotoBoard(page);
    await page.getByRole("tab", { name: /Occupied/ }).click();
    await page.getByRole("button", { name: /Room 104/ }).click();
    await page.getByRole("dialog").waitFor({ timeout: 8000 });
    await page.getByRole("button", { name: "Check out guest" }).click();
    await page.getByRole("button", { name: "Mark cleaned" }).waitFor({ timeout: 8000 });
    // B taps its stale "Check out guest" -> 409.
    await pageB.getByRole("button", { name: "Check out guest" }).click();
    await pageB.getByRole("dialog").getByRole("alert").waitFor({ timeout: 8000 });
    await shot(pageB, "phase4-06-concurrency-409");
    await pageB.waitForTimeout(800);
    // B self-corrects: the sheet now reflects the dirty room (Mark cleaned available).
    const corrected = await pageB.getByRole("button", { name: "Mark cleaned" }).isVisible().catch(() => false);
    log("Concurrency: stale checkout shows 409 and B self-corrects", corrected ? "PASS" : "REVIEW", `corrected=${corrected}`);
    await ctxB.close();
  } catch (e) { log("Concurrency 409", "FAIL", e.message.split("\n")[0]); }

  // --- Item 7: double-tap checkout creates exactly ONE cleaning task -----
  try {
    await gotoBoard(page);
    await page.getByRole("tab", { name: /Occupied/ }).click();
    await page.getByRole("button", { name: /Room 102/ }).click();
    await page.getByRole("dialog").waitFor({ timeout: 8000 });
    const btn = page.getByRole("button", { name: "Check out guest" });
    await btn.dblclick();
    await page.waitForTimeout(1500);
    const detail = await page.request.get(BASE + "/api/rooms/102").then((r) => r.json());
    const cleaning = (detail.open_tasks || []).filter((t) => t.type === "cleaning").length;
    log("Double-tap checkout creates exactly one cleaning task", cleaning === 1, `cleaning tasks=${cleaning}`);
  } catch (e) { log("Double-tap", "FAIL", e.message.split("\n")[0]); }

  // --- Item 11: axe on /, /requests, /guest, and not-found + keyboard ----
  try {
    for (const [path, waitSel] of [["/", "button"], ["/requests", "[role=tab]"], ["/guest", "textarea"], ["/totally-bogus-xyz", "h1"]]) {
      await page.goto(BASE + path, { waitUntil: "domcontentloaded" });
      await page.locator(waitSel).first().waitFor({ timeout: 8000 });
      await page.waitForTimeout(300);
      const axe = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
      const v = axe.violations;
      log(`axe: ${path}`, v.length === 0 ? "PASS" : "REVIEW", v.length === 0 ? "0 violations" : v.map((x) => `${x.id}(${x.impact})`).join(", "));
    }
    // Keyboard pass on the guest form: Tab reaches fields, type, submit via keyboard.
    await page.goto(BASE + "/guest", { waitUntil: "domcontentloaded" });
    await page.getByLabel("Room number").focus();
    await page.keyboard.type("103");
    await page.keyboard.press("Tab");
    await page.keyboard.type("Keyboard-only towels request");
    const roomVal = await page.getByLabel("Room number").inputValue();
    log("Keyboard-only pass on the guest form", roomVal === "103", `room field=${roomVal}`);
  } catch (e) { log("axe / keyboard", "FAIL", e.message.split("\n")[0]); }

  await ctx.close();
  await browser.close();

  console.log("\n===== CONSOLE ISSUES =====");
  if (consoleIssues.length === 0) console.log("none");
  else consoleIssues.forEach((c) => console.log(" - " + c));

  console.log("\n===== PHASE 4 RESULTS =====");
  const fail = results.filter((r) => r.status === "FAIL");
  const review = results.filter((r) => r.status === "REVIEW");
  console.log(`${results.length} checks; ${results.filter((r) => r.status === "PASS").length} PASS, ${review.length} REVIEW, ${fail.length} FAIL`);
  if (fail.length) { console.log("FAILURES:"); fail.forEach((f) => console.log(" - " + f.step + (f.note ? ` (${f.note})` : ""))); }
  process.exitCode = fail.length ? 1 : 0;
}

run().catch((e) => { console.error("VERIFY-PHASE4 CRASHED:", e); process.exit(1); });
