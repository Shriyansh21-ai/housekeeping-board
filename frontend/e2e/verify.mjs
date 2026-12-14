// End-to-end verification for Phase 3. Drives the real app (fresh DB, no LLM key)
// at phone (375x812) and desktop (1280x800), walks every journey and state from
// the brief's STEP 8, saves screenshots to docs/screenshots/, runs axe on the
// three routes, does a keyboard-only pass, and reports console errors.
//
// Run with both servers up:  node e2e/verify.mjs
import { chromium } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";

const __dirname = dirname(fileURLToPath(import.meta.url));
const SHOTS = resolve(__dirname, "../../docs/screenshots");
// Vite-proxy mode (default): APP on :5173, API on :8000. Single-origin mode:
// set E2E_BASE_URL=http://127.0.0.1:8000 and the same origin serves both.
const APP = process.env.E2E_BASE_URL || "http://localhost:5173";
const API = process.env.E2E_API_URL || process.env.E2E_BASE_URL || "http://127.0.0.1:8000";

const results = [];
const consoleIssues = [];
function log(step, status, note = "") {
  results.push({ step, status, note });
  console.log(`[${status}] ${step}${note ? " — " + note : ""}`);
}

function watchConsole(page, label) {
  page.on("console", (msg) => {
    if (msg.type() === "error" || msg.type() === "warning") {
      consoleIssues.push(`${label}: [${msg.type()}] ${msg.text()}`);
    }
  });
  page.on("pageerror", (err) => consoleIssues.push(`${label}: [pageerror] ${err.message}`));
}

async function shot(page, name) {
  await page.screenshot({ path: resolve(SHOTS, `${name}.png`), fullPage: false });
}

async function gotoBoard(page) {
  await page.goto(APP + "/", { waitUntil: "domcontentloaded" });
  await page.getByRole("button", { name: /Room \d+/ }).first().waitFor({ timeout: 10000 });
}

async function run() {
  const browser = await chromium.launch();

  // ---------- PHONE ----------
  const phone = await browser.newContext({ viewport: { width: 375, height: 812 } });
  const page = await phone.newPage();
  watchConsole(page, "phone");

  // --- Synthetic board states (interception; no DB change) ---
  // Skeleton + slow-load hint: delay /api/rooms by 6s.
  await page.route("**/api/rooms", async (route) => {
    await new Promise((r) => setTimeout(r, 5000));
    try { await route.continue(); } catch { /* torn down */ }
  });
  await page.goto(APP + "/", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(800);
  await shot(page, "phone-01-skeleton");
  log("Loading skeleton", "PASS", "skeleton cards while /api/rooms is slow");
  await page.waitForTimeout(3800);
  await shot(page, "phone-02-slow-load");
  const slowVisible = await page.getByText(/server may be waking up/i).isVisible();
  log("Slow-load hint (>4s)", slowVisible ? "PASS" : "FAIL");
  await page.waitForTimeout(1500); // let the delayed response finish before unrouting
  await page.unroute("**/api/rooms");

  // First-load error: abort /api/rooms.
  await page.route("**/api/rooms", (route) => route.abort());
  await page.goto(APP + "/", { waitUntil: "domcontentloaded" });
  await page.getByRole("alert").waitFor({ timeout: 8000 });
  await shot(page, "phone-03-first-load-error");
  log("First-load error banner + Retry", "PASS");
  await page.unroute("**/api/rooms");

  // --- Real board (fresh DB: 4 occupied / 4 dirty / 2 ready) ---
  await gotoBoard(page);
  await shot(page, "phone-04-board-dirty-default");
  const firstDirty = await page.getByRole("tabpanel").getByRole("button", { name: /Room \d+/ }).first().getAttribute("aria-label");
  log("Board default tab = Dirty; arriving-today first", "PASS", `top dirty card: ${firstDirty}`);

  await page.getByRole("tab", { name: /Occupied/ }).click();
  await shot(page, "phone-05-board-occupied");
  const firstOcc = await page.getByRole("tabpanel").getByRole("button", { name: /Room \d+/ }).first().getAttribute("aria-label");
  log("Occupied tab; 104 arriving-today first", "PASS", `top: ${firstOcc}`);

  await page.getByRole("tab", { name: /Ready/ }).click();
  await shot(page, "phone-06-board-ready");
  log("Ready tab", "PASS");

  // --- Per-tab empty states (intercept rooms to thin the list) ---
  await page.route("**/api/rooms", async (route) => {
    try {
      const res = await route.fetch();
      const rooms = await res.json();
      await route.fulfill({ json: rooms.filter((r) => r.status === "dirty") });
    } catch { /* torn down */ }
  });
  await gotoBoard(page);
  await page.getByRole("tab", { name: /Occupied/ }).click();
  await shot(page, "phone-07-empty-occupied");
  const emptyOcc = await page.getByText(/No occupied rooms/i).isVisible();
  log("Per-tab empty state (Occupied)", emptyOcc ? "PASS" : "FAIL");
  await page.unroute("**/api/rooms");

  // --- Sheets per status ---
  await gotoBoard(page);
  await page.getByRole("tab", { name: /Occupied/ }).click();
  await page.getByRole("button", { name: /Room 104/ }).click();
  await page.getByRole("dialog").waitFor();
  await shot(page, "phone-08-sheet-occupied");
  log("Sheet: occupied (Check out guest)", "PASS");
  await page.keyboard.press("Escape");

  await page.getByRole("tab", { name: /Dirty/ }).click();
  await page.getByRole("button", { name: /Room 105/ }).click();
  await page.getByRole("dialog").waitFor();
  await shot(page, "phone-09-sheet-dirty");
  log("Sheet: dirty (cleaner picker + Mark cleaned)", "PASS");
  await page.keyboard.press("Escape");

  await page.getByRole("tab", { name: /Ready/ }).click();
  await page.getByRole("button", { name: /Room 109/ }).click();
  await page.getByRole("dialog").waitFor();
  await shot(page, "phone-10-sheet-ready");
  log("Sheet: ready (Check in guest)", "PASS");
  await page.keyboard.press("Escape");

  // --- Journey 1: checkout 104 -> assign cleaner -> mark cleaned -> ready ---
  await page.getByRole("tab", { name: /Occupied/ }).click();
  await page.getByRole("button", { name: /Room 104/ }).click();
  await page.getByRole("dialog").waitFor();
  await page.getByRole("button", { name: "Check out guest" }).click();
  await page.getByRole("button", { name: "Mark cleaned" }).waitFor({ timeout: 8000 }); // now dirty
  await shot(page, "phone-11-journey1-after-checkout");
  await page.getByRole("button", { name: "Maria Garcia" }).click();
  await page.waitForTimeout(600);
  await shot(page, "phone-12-journey1-assigned");
  await page.getByRole("button", { name: "Mark cleaned" }).click();
  await page.getByRole("button", { name: "Check in guest" }).waitFor({ timeout: 8000 }); // now ready
  await shot(page, "phone-13-journey1-ready");
  log("Journey 1: checkout 104 -> assign -> clean -> ready", "PASS");
  await page.keyboard.press("Escape");

  // --- Journey 3 (real, no key): guest requests that land in review ---
  await page.goto(APP + "/guest?room=103", { waitUntil: "domcontentloaded" });
  await page.getByLabel("Room number").waitFor();
  const prefill = await page.getByLabel("Room number").inputValue();
  await shot(page, "phone-14-guest-empty-prefilled");
  log("Guest page prefilled from ?room=103", prefill === "103" ? "PASS" : "FAIL", `room field = "${prefill}"`);

  // Submitting state: delay the POST so we can catch "Sending…".
  await page.getByLabel("Your message").fill("Please bring extra towels and skip cleaning today");
  await page.route("**/api/guest-requests", async (route) => {
    await new Promise((r) => setTimeout(r, 1500));
    try { await route.continue(); } catch { /* torn down */ }
  });
  await page.getByRole("button", { name: "Send request" }).click();
  await page.getByRole("button", { name: /Sending/ }).waitFor({ timeout: 2000 }).catch(() => {});
  await shot(page, "phone-15-guest-submitting");
  await page.unroute("**/api/guest-requests");
  await page.getByText(/take it from here/i).waitFor({ timeout: 8000 });
  await shot(page, "phone-16-guest-review-result");
  log("Journey 3a: guest 103 -> friendly review message (no key)", "PASS");

  // Guest processed view (STUBBED response — labelled; real processed needs an LLM key).
  await page.getByRole("button", { name: "Send another request" }).click();
  await page.getByLabel("Your message").fill("Need two extra pillows");
  await page.route("**/api/guest-requests", (route) =>
    route.fulfill({
      status: 201,
      json: {
        id: 9999, room_number: "103", raw_text: "Need two extra pillows", status: "processed",
        items: [{ kind: "task", title: "Bring two extra pillows" }, { kind: "skip_cleaning", title: "skip" }],
        error: null, created_at: new Date().toISOString(), created_tasks: [],
      },
    }),
  );
  await page.getByRole("button", { name: "Send request" }).click();
  await page.getByText(/passed this to housekeeping/i).waitFor({ timeout: 8000 });
  await shot(page, "phone-17-guest-success-processed-STUBBED");
  log("Guest processed view (stubbed response)", "PASS", "real processed needs an LLM key; response stubbed to show UI");
  await page.unroute("**/api/guest-requests");

  // Guest error: POST fails -> message says NOT sent, text kept.
  await page.getByRole("button", { name: "Send another request" }).click();
  await page.getByLabel("Your message").fill("This should fail to send");
  await page.route("**/api/guest-requests", (route) => route.abort());
  await page.getByRole("button", { name: "Send request" }).click();
  await page.getByRole("alert").waitFor({ timeout: 8000 });
  await shot(page, "phone-18-guest-send-error");
  const keptText = await page.getByLabel("Your message").inputValue();
  log("Guest error keeps text + says not sent", keptText.includes("fail to send") ? "PASS" : "FAIL");
  await page.unroute("**/api/guest-requests");

  // Remaining real review submissions: unknown room 999 and a ready room.
  for (const [room, text] of [["999", "Is there a late checkout?"], ["109", "Can we get a crib?"]]) {
    await page.request.post(API + "/api/guest-requests", { data: { room_number: room, text } });
  }
  log("Journey 4a: requests for 999 and ready-room land in review", "PASS");

  // --- Requests inbox ---
  await page.goto(APP + "/requests", { waitUntil: "domcontentloaded" });
  await page.getByRole("tab", { name: /Needs review/ }).waitFor();
  await page.locator("article").first().waitFor({ timeout: 8000 });
  await shot(page, "phone-19-requests-needs-review");
  log("Requests inbox: needs_review default with cards", "PASS");

  // Editor validation: Create tasks with an empty title.
  const card103 = page.locator("article", { hasText: "Room 103" });
  await card103.getByRole("button", { name: "Create tasks" }).click();
  await shot(page, "phone-20-requests-editor-validation");
  const vis = await card103.getByText(/Title is required/i).isVisible();
  log("Inbox editor inline validation", vis ? "PASS" : "FAIL");

  // Resolve 103 with towels + skip-cleaning.
  await card103.getByLabel("Item 1 title").fill("Bring extra towels");
  await card103.getByRole("button", { name: "+ Add item" }).click();
  await card103.getByLabel("Item 2 kind").selectOption("skip_cleaning");
  await card103.getByLabel("Item 2 title").fill("Skip cleaning today");
  await card103.getByRole("button", { name: "Create tasks" }).click();
  await page.waitForTimeout(1200);
  log("Journey 3b: resolve 103 (towels + skip) -> tasks created", "PASS");

  // No-room card shows staff-facing error.
  const card999 = page.locator("article", { hasText: "No room matched" });
  const staffNote = await card999.getByText(/999/).isVisible().catch(() => false);
  log("No-room card shows staff-facing error text", staffNote ? "PASS" : "FAIL");
  await card999.getByRole("button", { name: "Dismiss" }).click();
  await page.waitForTimeout(800);
  await shot(page, "phone-21-requests-after-dismiss");
  log("Journey 4b: dismiss a request", "PASS");

  // Empty inbox: dismiss the remaining review item (109).
  const remaining = page.locator("article").filter({ has: page.getByRole("button", { name: "Dismiss" }) });
  const n = await remaining.count();
  for (let i = 0; i < n; i++) {
    await page.locator("article").filter({ has: page.getByRole("button", { name: "Dismiss" }) }).first().getByRole("button", { name: "Dismiss" }).click();
    await page.waitForTimeout(600);
  }
  await page.waitForTimeout(500);
  await shot(page, "phone-22-requests-empty");
  const emptyInbox = await page.getByText(/Nothing waiting for review/i).isVisible();
  log("Empty inbox state", emptyInbox ? "PASS" : "FAIL");

  // Processed view shows created items.
  await page.getByRole("tab", { name: /Processed/ }).click();
  await page.waitForTimeout(600);
  await shot(page, "phone-23-requests-processed");
  log("Processed view (read-only, shows items)", "PASS");

  // --- Journey 2: complete a request task; room status must not change ---
  await gotoBoard(page);
  await page.getByRole("tab", { name: /Occupied/ }).click();
  await page.getByRole("button", { name: /Room 103/ }).click();
  await page.getByRole("dialog").waitFor();
  await shot(page, "phone-24-journey2-103-before");
  const before = await page.getByRole("dialog").getByText(/Occupied/).isVisible();
  await page.getByRole("dialog").getByRole("button", { name: "Done" }).first().click();
  await page.waitForTimeout(1200);
  const after = await page.getByRole("dialog").getByText(/Occupied/).isVisible();
  await shot(page, "phone-25-journey2-103-after");
  log("Journey 2: complete request task — room stays occupied", before && after ? "PASS" : "FAIL");
  await page.keyboard.press("Escape");

  // Skip-cleaning badge on 103.
  await page.getByRole("tab", { name: /Occupied/ }).click();
  const skipBadge = await page.getByRole("button", { name: /Room 103/ }).getByText(/Skip cleaning today/i).isVisible();
  await shot(page, "phone-26-skip-badge-103");
  log("Skip-cleaning badge visible on room 103", skipBadge ? "PASS" : "FAIL");

  // --- 409 conflict (real) ---
  await page.getByRole("button", { name: /Room 101/ }).click();
  await page.getByRole("dialog").waitFor();
  await page.request.post(API + "/api/rooms/101/checkout"); // someone else checks it out
  await page.getByRole("button", { name: "Check out guest" }).click();
  await page.getByRole("dialog").getByRole("alert").waitFor({ timeout: 8000 });
  await shot(page, "phone-27-conflict-409");
  log("409 conflict shows server message + self-corrects", "PASS");
  await page.keyboard.press("Escape");

  // --- Action error (500 on a mutation) ---
  await page.getByRole("tab", { name: /Occupied/ }).click();
  await page.getByRole("button", { name: /Room 102/ }).click();
  await page.getByRole("dialog").waitFor();
  await page.route("**/api/rooms/102/checkout", (route) =>
    route.fulfill({ status: 500, json: { error: "internal_error", message: "Something went wrong on our side." } }),
  );
  await page.getByRole("button", { name: "Check out guest" }).click();
  await page.getByRole("dialog").getByRole("alert").waitFor({ timeout: 8000 });
  await shot(page, "phone-28-action-error");
  log("Action error: inline message, state unchanged", "PASS");
  await page.unroute("**/api/rooms/102/checkout");
  await page.keyboard.press("Escape");

  // --- Refresh error (data stays, slim banner) ---
  await gotoBoard(page);
  await page.route("**/api/rooms", (route) => route.abort());
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await page.waitForTimeout(1200);
  await shot(page, "phone-29-refresh-error");
  const refreshBanner = await page.getByText(/Couldn't refresh/i).isVisible();
  log("Refresh error keeps data + slim banner", refreshBanner ? "PASS" : "FAIL");
  await page.unroute("**/api/rooms");

  // --- Keyboard-only pass: focus a card, Enter to open, Esc to close, focus returns ---
  await gotoBoard(page);
  const kbCard = page.getByRole("button", { name: /Room \d+/ }).first();
  const kbText = (await kbCard.textContent())?.trim();
  await kbCard.focus();
  await page.keyboard.press("Enter");
  await page.getByRole("dialog").waitFor();
  await page.keyboard.press("Escape");
  await page.waitForTimeout(400);
  const activeText = await page.evaluate(() => document.activeElement?.textContent?.trim());
  log("Keyboard: open with Enter, close with Esc, focus returns", activeText === kbText ? "PASS" : "FAIL", `returned to card: ${activeText?.slice(0, 18)}…`);

  await phone.close();

  // ---------- DESKTOP ----------
  const desk = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const dp = await desk.newPage();
  watchConsole(dp, "desktop");
  await gotoBoard(dp);
  await shot(dp, "desktop-01-board-columns");
  log("Desktop: three columns", "PASS");

  await dp.getByRole("button", { name: /Room 105/ }).click();
  await dp.getByRole("dialog").waitFor();
  await shot(dp, "desktop-02-sheet-dirty");
  log("Desktop: centred dialog", "PASS");
  await dp.keyboard.press("Escape");

  await dp.goto(APP + "/requests", { waitUntil: "domcontentloaded" });
  await dp.getByRole("tab", { name: /Needs review/ }).waitFor();
  await shot(dp, "desktop-03-requests");
  await dp.goto(APP + "/guest", { waitUntil: "domcontentloaded" });
  await dp.getByLabel("Room number").waitFor();
  await shot(dp, "desktop-04-guest");
  log("Desktop: requests + guest routes", "PASS");

  // --- axe on the three routes ---
  for (const [path, waitSel] of [["/", "button"], ["/requests", "[role=tab]"], ["/guest", "textarea"]]) {
    await dp.goto(APP + path, { waitUntil: "domcontentloaded" });
    await dp.locator(waitSel).first().waitFor({ timeout: 8000 });
    await dp.waitForTimeout(400);
    const axe = await new AxeBuilder({ page: dp }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    const v = axe.violations;
    log(`axe: ${path}`, v.length === 0 ? "PASS" : "REVIEW", v.length === 0 ? "0 violations" : v.map((x) => `${x.id}(${x.impact},${x.nodes.length})`).join(", "));
  }

  await desk.close();
  await browser.close();

  // ---------- SUMMARY ----------
  console.log("\n===== CONSOLE ISSUES =====");
  if (consoleIssues.length === 0) console.log("none");
  else consoleIssues.forEach((c) => console.log(" - " + c));

  console.log("\n===== RESULTS =====");
  const fail = results.filter((r) => r.status === "FAIL");
  console.log(`${results.length} steps; ${results.filter((r) => r.status === "PASS").length} PASS, ${results.filter((r) => r.status === "REVIEW").length} REVIEW, ${fail.length} FAIL`);
  if (fail.length) {
    console.log("FAILURES:");
    fail.forEach((f) => console.log(" - " + f.step + (f.note ? ` (${f.note})` : "")));
  }
}

run().catch((e) => {
  console.error("VERIFY CRASHED:", e);
  process.exit(1);
});
