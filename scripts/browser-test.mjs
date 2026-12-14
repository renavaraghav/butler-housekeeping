// Run against a disposable database. The reviewer's running hotel stays available throughout the test.
import assert from "node:assert/strict";
import { spawn, execFileSync } from "node:child_process";
import { mkdtempSync, mkdirSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const root = path.dirname(path.dirname(fileURLToPath(import.meta.url)));
const require = createRequire(path.join(root, "frontend/package.json"));
const { chromium } = require("playwright");
const temp = mkdtempSync(path.join(tmpdir(), "butler-browser-"));
const dbFile = path.join(temp, "hotel.sqlite3");
const testPostgres = process.env.BUTLER_BROWSER_POSTGRES_URL;
if (testPostgres) {
  const db = new URL(testPostgres);
  assert.equal(db.hostname, "127.0.0.1");
  assert.equal(db.pathname, "/butler_browser_test");
}
const python =
  process.env.BUTLER_PYTHON ||
  path.join(
    root,
    process.platform === "win32"
      ? ".venv/Scripts/python.exe"
      : ".venv/bin/python",
  );
const record = process.argv.includes("--record");
const liveAI = process.argv.includes("--live-ai") || record;
const port = Number(process.env.BUTLER_TEST_PORT || 8137);
const origin = "http://127.0.0.1:" + port;
const output = path.join(root, "demo");
const problems = [];
let browser, server, context, activePage;
let serverLog = "";
async function serve() {
  if (
    await fetch(origin + "/api/health").then(
      () => true,
      () => false,
    )
  )
    throw Error("Test port is already in use");
  server = spawn(
    python,
    [
      "-m",
      "uvicorn",
      "backend.main:app",
      "--host",
      "127.0.0.1",
      "--port",
      String(port),
    ],
    {
      cwd: root,
      env: {
        ...process.env,
        BUTLER_DB_PATH: dbFile,
        BUTLER_POSTGRES_URL: testPostgres || "",
        BUTLER_AI_PROVIDER: "local",
        BUTLER_FAST_LOCAL: liveAI ? "1" : "0",
        PYTHONUTF8: "1",
      },
      windowsHide: true,
      stdio: ["ignore", "pipe", "pipe"],
    },
  );
  server.stderr.on("data", (v) => {
    serverLog = (serverLog + v).slice(-4000);
  });
  server.stdout.resume();
  for (let i = 0; i < 120; i++) {
    if (server.exitCode !== null) throw Error(serverLog);
    if (
      await fetch(origin + "/api/health").then(
        (r) => r.ok,
        () => false,
      )
    )
      return;
    await delay(500);
  }
  throw Error("Test API did not start. " + serverLog);
}
async function shutdown() {
  if (!server || server.exitCode !== null) return;
  const exited = new Promise((resolve) => server.once("exit", resolve));
  server.kill();
  await exited;
}
async function main() {
  assert(
    existsSync(path.join(root, "frontend/dist/index.html")),
    "Run npm run build first",
  );
  await serve();
  browser = await chromium.launch({
    executablePath: process.env.BUTLER_BROWSER_PATH,
    channel:
      process.env.BUTLER_BROWSER_CHANNEL || (record ? undefined : "chrome"),
    headless: true,
    slowMo: record ? 260 : 0,
  });
  context = await browser.newContext({
    viewport: { width: 1360, height: 900 },
    locale: "en-US",
    timezoneId: "Asia/Kolkata",
    ...(record
      ? { recordVideo: { dir: temp, size: { width: 1360, height: 900 } } }
      : {}),
  });
  const page = await context.newPage();
  const startedAt = Date.now();
  const elapsed = () => (Date.now() - startedAt) / 1000;
  const cues = [];
  let processingStart, processingEnd;
  // Track actual starts, including repeated cached cues, without recording device audio.
  await page.exposeFunction("reportCue", (name) =>
    cues.push({ name, time: elapsed() }),
  );
  await page.addInitScript(() => {
    const names = new WeakMap();
    const read = Response.prototype.arrayBuffer;
    Response.prototype.arrayBuffer = async function (...args) {
      const bytes = await read.apply(this, args);
      const match = this.url.match(/\/sounds\/([a-z]+)\.wav/);
      if (match) names.set(bytes, match[1]);
      return bytes;
    };
    const decode = AudioContext.prototype.decodeAudioData;
    AudioContext.prototype.decodeAudioData = async function (bytes) {
      const decoded = await decode.call(this, bytes);
      names.set(decoded, names.get(bytes));
      return decoded;
    };
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) {
      start.apply(this, args);
      const name = names.get(this.buffer);
      if (name) void window.reportCue(name);
    };
  });
  activePage = page;
  page.on("pageerror", (e) => problems.push(e.message));
  page.setDefaultTimeout(30000);
  const button = (name) => page.getByRole("button", { name, exact: true });
  const room = (n, status) => button("Room " + n + " · " + status);
  const dialog = () => page.getByRole("dialog");
  const pause = () => (record ? delay(850) : Promise.resolve());
  const snapshot = async (name) => {
    await page.screenshot({ path: path.join(temp, name + ".png") });
  };
  const state = async () => {
    const response = await page.request.get(origin + "/api/workspace");
    assert(response.ok());
    return response.json();
  };
  await page.goto(origin);
  await button("Enter Demo").waitFor();
  assert.equal(cues.length, 0);
  await snapshot("login");
  await pause();
  await button("Enter Demo").click();
  await room(103, "Occupied").waitFor();
  await page.evaluate(() => document.fonts.ready);
  await snapshot("lobby");
  await pause();
  let data = await state();
  assert.equal(data.rooms.length, 10);
  if (!record) {
    await button("Profile").click();
    for (const language of ["hi", "ta", "te", "bn", "kn", "ml", "ja"]) {
      await dialog().locator(".language select").selectOption(language);
      await page.waitForFunction(
        (code) => document.documentElement.lang === code,
        language,
      );
      assert(!(await page.locator(".main-nav").innerText()).includes("Home"));
      assert(!(await page.locator(".board").innerText()).includes("Occupied"));
    }
    await dialog().locator(".language select").selectOption("en");
    await button("Close").click();
    console.log("PASS all eight interface languages");
  }
  await room(103, "Occupied").click();
  await pause();
  await button("Check guest out").click();
  await room(103, "Dirty").waitFor();
  await page.waitForTimeout(280);
  assert(cues.some((c) => c.name === "checkout"));
  await pause();
  const roomId = data.rooms.find((r) => r.room_number === 103).id;
  assert(
    (await state()).tasks.some(
      (t) => t.turnover && t.room_id === roomId && t.status === "pending",
    ),
  );
  await room(103, "Dirty").click();
  await pause();
  await button("Mark as cleaned").click();
  await room(103, "Ready").waitFor();
  await page.waitForTimeout(280);
  assert(cues.some((c) => c.name === "clean"));
  await pause();
  await button("Undo").click();
  await room(103, "Dirty").waitFor();
  await room(103, "Dirty").click();
  await button("Mark as cleaned").click();
  await room(103, "Ready").waitFor();
  await button("Next rooms").click();
  await page.waitForFunction(
    () => document.querySelector(".room-scroll").scrollLeft > 200,
  );
  await page.getByText("Room positions 5–8 / 8").waitFor();
  await pause();
  await button("Floor 2").click();
  await room(201, "Dirty").waitFor();
  await pause();
  await button("Floor 1").click();
  console.log(
    "PASS checkout, cleaning, undo, floor paging and pending turnover consistency",
  );

  await button("Requests").click();
  await page.locator(".task-card").filter({ hasText: "Extra towels" }).click();
  await pause();
  await button("Mark complete").click();
  await button("Completed").click();
  await page
    .locator(".task-card.finished")
    .filter({ hasText: "Extra towels" })
    .waitFor();
  await button("Complaints").click();
  await page
    .locator(".task-card")
    .filter({ hasText: "AC making noise" })
    .waitFor();
  await pause();
  await button("Butler AI").click();
  const roomChoice = dialog().getByRole("combobox", { name: "Room number" });
  assert.equal(await roomChoice.locator("option").count(), 11);
  await roomChoice.selectOption("102");
  await snapshot("assistant");
  if (liveAI) {
    const guestText =
      "Please bring extra towels. The AC is making a strange noise. Please skip cleaning today.";
    await page.getByLabel("Guest message", { exact: true }).fill(guestText);
    processingStart = elapsed();
    await button("Process message").click();
    await dialog()
      .locator(".assistant-result")
      .getByText("Added to the task list.", { exact: true })
      .waitFor({ timeout: 15000 });
    processingEnd = elapsed();
    console.log(
      "Three-part submission through rendered task result (seconds)",
      processingEnd - processingStart,
    );
    assert.match(
      await dialog().locator(".assistant-result").innerText(),
      /Added to the task list/,
    );
    data = await state();
    assert.equal(data.messages[0].original_message, guestText);
    assert.equal(data.messages[0].room_number, 102);
    assert.equal(await roomChoice.inputValue(), "");
    const generated = data.tasks.filter(
      (t) => t.guest_request_id === data.messages[0].id,
    );
    assert.deepEqual(generated.map((t) => t.type).sort(), [
      "complaint",
      "note",
      "request",
    ]);
    assert(
      generated.every(
        (t) =>
          t.status === "pending" &&
          t.room_id === data.rooms.find((r) => r.room_number === 102).id,
      ),
    );
    assert.equal(
      generated.find((t) => t.type === "complaint").assigned_to,
      "Maintenance",
    );
    console.log(
      "PASS reviewed local routes split three items, routed AC to maintenance and preserved pending state",
    );
    await dialog().locator(".assistant-result").scrollIntoViewIfNeeded();
    await pause();
    await pause();
    await pause();
  } else {
    await page
      .getByLabel("Guest message", { exact: true })
      .fill("Please bring two towels.");
    await button("Process message").click();
    await dialog()
      .getByText("Added to the task list.", { exact: true })
      .waitFor();
  }
  // The reply cue deliberately waits 260 ms for the send cue, even on instant results.
  for (let i=0; i<30 && !cues.some(c => c.name === "reply"); i++) await delay(50);
  assert(cues.some((c) => c.name === "send"));
  assert(cues.some((c) => c.name === "reply"));
  if (liveAI) {
    const fault = "My bedside lamp keeps switching off after a minute.";
    await roomChoice.selectOption("103");
    await page.getByLabel("Guest message", { exact: true }).fill(fault);
    const submitted = elapsed();
    await button("Process message").click();
    const result = dialog().locator(".assistant-result .task-card");
    await result.getByText(fault, { exact: true }).waitFor({timeout: 45000});
    assert.match(await result.innerText(), /Maintenance/);
    const latest = await state();
    const saved = latest.tasks.find(t => t.guest_request_id === latest.messages[0].id);
    assert.equal(saved.type, "complaint");
    assert.equal(saved.status, "pending");
    assert.equal(saved.room_id, latest.rooms.find(r => r.room_number === 103).id);
    console.log("PASS new complaint to rendered task (seconds)", elapsed() - submitted);
    await pause();
    await pause();
  }
  await page
    .getByLabel("Guest message", { exact: true })
    .fill("Please bring water.");
  await button("Process message").click();
  await dialog()
    .getByText("Sent for manual review.", { exact: true })
    .waitFor();
  await page.waitForTimeout(480);
  assert(cues.some((c) => c.name === "review"));
  await button("Close").click();
  await button("Notifications").click();
  await dialog()
    .getByRole("button", { name: /Please bring water/ })
    .click();
  await page
    .getByRole("combobox", { name: "Room number", exact: true })
    .selectOption(String(roomId));
  await page.getByLabel("Title", { exact: true }).fill("Bring water");
  await page
    .getByLabel("Description", { exact: true })
    .fill("Deliver drinking water.");
  await button("Finish review").click();
  await dialog().waitFor({ state: "hidden" });
  assert(
    (await state()).messages.some(
      (m) =>
        m.original_message === "Please bring water." &&
        m.ai_processing_status === "reviewed",
    ),
  );
  await button("Rooms").click();
  await page.waitForTimeout(380);
  assert.equal(await page.locator(".room-group").count(), 3);
  assert.equal(await page.locator(".room-group .room-tile").count(), 10);
  await snapshot("grouped");
  await room(101, "Ready").click();
  await button("Check guest in").click();
  await room(101, "Occupied").waitFor();
  await pause();
  await button("Undo").click();
  await room(101, "Ready").click();
  await button("Mark dirty").click();
  await room(101, "Dirty").waitFor();
  await page.waitForTimeout(680);
  await button("Undo").click();
  await room(101, "Ready").waitFor();
  await button("Home").click();
  await page.waitForTimeout(530);
  for (const name of ["lobby", "rooms", "tidy"]) {
    assert(
      cues.some((c) => c.name === name),
      name + " cue missing",
    );
  }
  for (const mode of ["evening", "dark", "morning"]) {
    await page.locator(".theme-button").click();
    await page.waitForTimeout(540);
    await pause();
    await snapshot(mode);
    assert.equal(await page.locator("html").getAttribute("data-theme"), mode);
    assert(
      cues.some((c) => c.name === mode),
      mode + " cue missing",
    );
  }
  await button("Calendar").click();
  await dialog().locator(".activity div").first().waitFor();
  await button("Next").click();
  await dialog()
    .getByRole("combobox", { name: "Room number" })
    .selectOption(String(roomId));
  await dialog().getByLabel("Guest name (optional)").fill("Alex");
  await button("Book room").click();
  await dialog().locator(".booking").waitFor();
  await snapshot("calendar");
  await dialog()
    .getByRole("combobox", { name: "Room number" })
    .selectOption(String(roomId));
  await dialog().getByLabel("Guest name (optional)").fill("Sam");
  await button("Send for review").click();
  await button("Booking review").click();
  await dialog().locator(".issue").getByText(/Sam/).waitFor();
  await snapshot("conflict");
  await pause();
  await dialog()
    .locator(".issue select")
    .selectOption(String(data.rooms.find((r) => r.room_number === 104).id));
  await button("Reassign room").click();
  await dialog().locator(".issue").waitFor({ state: "hidden" });
  assert.equal((await state()).bookings.length, 2);
  await button("Close").click();
  await button("Calendar").click();
  await button("Next").click();
  await dialog()
    .locator(".booking")
    .first()
    .getByRole("button", { name: "Cancel booking" })
    .click();
  await button("Confirm").click();
  await page.waitForFunction(
    () => document.querySelectorAll(".booking").length === 1,
  );
  await button("Cancel booking").click();
  await button("Confirm").click();
  await dialog().locator(".booking").waitFor({ state: "hidden" });
  await button("Close").click();
  console.log(
    "PASS check-in, grouped rooms, three theme cues, history, double-booking review and reassignment",
  );
  await button("Calendar").click();
  const arrivalRoom = data.rooms.find((r) => r.room_number === 201);
  await dialog()
    .getByRole("combobox", { name: "Room number" })
    .selectOption(String(arrivalRoom.id));
  await button("Book room").click();
  await dialog().locator(".booking").waitFor();
  await button("Close").click();
  await button("Rooms").click();
  await page
    .locator(".room-group")
    .first()
    .locator(".room-tile")
    .first()
    .locator(".arrival")
    .waitFor();
  assert.match(
    await page
      .locator(".room-group .room-tile")
      .first()
      .getAttribute("aria-label"),
    /201/,
  );
  await snapshot("arrivals");
  await pause();
  await button("Home").click();
  console.log("PASS today’s arrival first in the dirty group");
  if (record) {
    await page.goto(origin + "/guest");
    await page.getByLabel("First name").fill("Asha");
    await page.getByLabel("Room number").fill("102");
    await pause();
    await button("Open Help Agent").click();
    await pause();
    await button("Extra towels").click();
    await page.getByRole("status").waitFor();
    await pause();
    await page
      .getByLabel("Your message")
      .fill(
        "Please bring extra towels. The AC is making a strange noise. Please skip cleaning today.",
      );
    await button("Send message").click();
    await page
      .getByRole("status")
      .getByText(/making a strange noise/)
      .waitFor();
    await pause();
    await page.goto(origin + "/#home");
    await button("Notifications").click();
    await dialog().locator(".guest-inbox .task-card").nth(3).waitFor();
    await pause();
    await pause();
    await button("Close").click();
    console.log(
      "PASS guest confirmation and all three pending items routed to staff",
    );
  }
  await button("Profile").click();
  await page.getByRole("switch").click();
  await page.waitForTimeout(150);
  const mutedCount = cues.length;
  await page.getByLabel("Language", { exact: true }).selectOption("ja");
  await page.waitForFunction(() => document.documentElement.lang === "ja");
  assert(!(await dialog().innerText()).includes("Sound effects"));
  await pause();
  await dialog().locator(".language select").selectOption("en");
  await button("Close").click();
  await page.waitForTimeout(200);
  assert.equal(cues.length, mutedCount);
  console.log("PASS actual Web Audio playback, distinct AI cues and mute", [
    ...new Set(cues.map((c) => c.name)),
  ]);
  console.log(
    "PASS request completion, complaint list, review queue, manual triage, language and sound controls",
  );
  if (record) {
    await button("Home").click();
    await page.evaluate(() => window.scrollTo(0, 0));
    await pause();
    const video = page.video();
    await context.close();
    mkdirSync(output, { recursive: true });
    const raw = await video.path();
    console.log("Source video: " + raw);
    console.log(JSON.stringify({ processingStart, processingEnd, cues }));
    execFileSync(
      python,
      [
        path.join(root, "scripts", "encode_demo.py"),
        raw,
        JSON.stringify({ processingStart, processingEnd, cues }),
      ],
      { cwd: root, stdio: "inherit" },
    );
    context = await browser.newContext();
  }
  const mobile = await context.newPage({
    viewport: { width: 390, height: 844 },
  });
  await mobile.setViewportSize({ width: 390, height: 844 });
  activePage = mobile;
  await mobile.goto(origin + "/demo");
  await mobile
    .getByRole("button", { name: "Room 101 · Ready", exact: true })
    .waitFor();
  assert.equal(new URL(mobile.url()).pathname, "/demo");
  const reviewer = await browser.newContext();
  try {
    const shared = await reviewer.newPage();
    await shared.goto(mobile.url());
    await shared.getByRole("button", { name: "Room 101 · Ready", exact: true }).waitFor();
    await shared.goto(origin + "/login");
    await shared.getByRole("button", { name: "Profile", exact: true }).click();
    await shared.getByRole("button", { name: "Sign out", exact: true }).click();
    await shared.getByRole("heading", { name: "Welcome back." }).waitFor();
    assert.equal(new URL(shared.url()).pathname, "/login");
  } finally {
    await reviewer.close();
  }
  console.log("PASS demo URL can be shared without a session, and sign-out opens staff login");
  for (const width of [320, 390, 768, 1280]) {
    await mobile.setViewportSize({ width, height: 844 });
    const bounds = await mobile.evaluate(() => ({
      scroll: document.documentElement.scrollWidth,
      viewport: innerWidth,
    }));
    assert(bounds.scroll <= bounds.viewport, "Horizontal overflow at " + width);
    if (width === 390)
      await mobile.screenshot({
        path: path.join(temp, "mobile.png"),
        fullPage: false,
      });
  }
  await mobile.setViewportSize({ width: 390, height: 844 });
  await mobile
    .getByRole("button", { name: "Guest assistant", exact: true })
    .click();
  await mobile.getByLabel("Guest message", { exact: true }).waitFor();
  await mobile.getByRole("button", { name: "Close", exact: true }).click();
  await mobile.getByRole("button", { name: "Rooms", exact: true }).click();
  await mobile.locator(".status-board").waitFor();
  await mobile.screenshot({ path: path.join(temp, "mobile-rooms.png") });
  assert(
    await mobile.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  await mobile.getByRole("button", { name: "By floor", exact: true }).click();
  await mobile.getByRole("button", { name: "Floor 2", exact: true }).click();
  await mobile
    .getByRole("button", { name: "Room 201 · Dirty", exact: true })
    .waitFor();
  await mobile.getByRole("button", { name: "Floor 1", exact: true }).click();
  await mobile.getByRole("button", { name: "Home", exact: true }).click();
  for (const label of ["Pending requests", "Open complaints"]) {
    await mobile.getByRole("button", { name: new RegExp(label) }).click();
    await mobile
      .getByRole("button", { name: "Pending", pressed: true })
      .waitFor();
    await mobile.getByRole("button", { name: "Home", exact: true }).click();
  }
  await mobile
    .getByRole("button", { name: "Room 101 · Ready", exact: true })
    .click();
  await mobile
    .getByRole("dialog")
    .getByText("Floor 1", { exact: true })
    .waitFor();
  await mobile.getByRole("button", { name: "Close", exact: true }).click();
  console.log(
    "PASS mobile assistant, summary shortcuts, pending filters and room details",
  );
  await shutdown();
  await serve();
  await mobile.reload();
  await mobile
    .getByRole("button", { name: "Room 103 · Ready", exact: true })
    .waitFor();
  const restarted = await mobile.request.get(origin + "/api/workspace");
  assert(restarted.ok());
  const persisted = await restarted.json();
  assert.equal(persisted.rooms.length, 10);
  assert.equal(persisted.messages.filter(m => m.ai_processing_status === "reviewed").length, 1);
  const guest = await browser.newPage({
    viewport: { width: 390, height: 844 },
  });
  activePage = guest;
  guest.on("pageerror", (e) => problems.push(e.message));
  await guest.goto(origin + "/guest");
  assert.equal(
    (await guest.request.get(origin + "/api/workspace")).status(),
    401,
  );
  await guest.getByLabel("First name").fill("Mira");
  await guest.getByLabel("Room number").fill("102");
  await guest.getByRole("button", { name: "Open Help Agent" }).click();
  await guest.getByText(/Hi, Mira!/).waitFor();
  for (const code of ["hi", "ta", "te", "bn", "kn", "ml", "ja", "en"]) {
    await guest.locator(".language select").selectOption(code);
    await guest.waitForFunction(
      (lang) => document.documentElement.lang === lang,
      code,
    );
    if (code !== "en")
      assert(
        !(await guest.locator("main").innerText()).includes("How can we help?"),
      );
    assert(
      await guest.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    );
  }
  for (const name of ["Extra towels", "Water bottles", "Extra pillows"]) {
    await guest.getByRole("button", { name, exact: true }).click();
    await guest.getByRole("status").getByText(name, { exact: true }).waitFor();
  }
  await guest.screenshot({ path: path.join(temp, "guest.png") });
  await guest.getByLabel("Your message").fill("Please bring two pillows.");
  await guest.getByRole("button", { name: "Send message" }).click();
  await guest
    .getByRole("status")
    .getByText("Please bring two pillows.")
    .waitFor();
  activePage = mobile;
  await mobile.bringToFront();
  await mobile
    .locator(".notify-btn i")
    .getByText(record ? "6" : "4", { exact: true })
    .waitFor({ timeout: 20000 });
  await mobile.locator(".notify-btn").click();
  await mobile
    .locator(".guest-inbox")
    .getByText("Please bring two pillows.")
    .first()
    .waitFor();
  const updated = await (
    await mobile.request.get(origin + "/api/workspace")
  ).json();
  const incoming = updated.messages.filter((m) => m.guest_name === "Mira");
  assert.equal(incoming.length, 4);
  assert.equal(
    updated.tasks.filter(
      (t) =>
        incoming.some((m) => m.id === t.guest_request_id) &&
        t.status === "pending",
    ).length,
    4,
  );
  await guest.close();
  console.log(
    "PASS guest login, localization, all quick requests, typed message and live staff inbox",
  );
  assert.deepEqual(problems, []);
  console.log(
    "PASS mobile/tablet/desktop layout, browser console, database and session persistence after backend restart",
  );
  console.log("Test screenshots: " + temp);
}
try {
  await main();
} catch (error) {
  if (activePage && !activePage.isClosed()) {
    try {
      console.error(
        await activePage.locator("body").ariaSnapshot({ timeout: 3000 }),
      );
      await activePage.screenshot({
        path: path.join(temp, "failure.png"),
        timeout: 5000,
      });
    } catch (captureError) {
      console.error(
        "Could not capture failure screenshot",
        captureError.message,
      );
    }
  }
  console.error("Failure artifacts: " + temp);
  throw error;
} finally {
  await browser?.close();
  await shutdown();
}
