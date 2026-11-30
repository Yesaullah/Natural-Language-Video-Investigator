// Automated browser check and video-only backup recording of the demo.
//
//   node experiments/demo_check/browser_check.js            (record, checks, kill)
//   node experiments/demo_check/browser_check.js kill       (only the named parts)
//
// Starts run_demo.ps1 itself (port 8000 must be free, one model-loading process at a time),
// drives installed Chrome headless, and stops the server at the end. Playwright is not a
// project dependency: set PLAYWRIGHT_CORE to a playwright-core folder if require() cannot
// find it. It checks that the page behaves, not that any answer is right, and no sound is
// recorded or heard.
//
// Writes results/demo-rehearsal/browser-check-<date>[-<parts>].json and, for the record part,
// a recording under index/demo-recording/ (untracked: it shows third-party video frames).
const { spawn, execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");
const { chromium } = require(process.env.PLAYWRIGHT_CORE || "playwright-core");

const ROOT = path.resolve(__dirname, "..", "..");
const URL_ = "http://127.0.0.1:8000";
const now = new Date();
const DATE = [now.getFullYear(), now.getMonth() + 1, now.getDate()].map((n) => String(n).padStart(2, "0")).join("-");
const PARTS = process.argv.slice(2);
const OUT = path.join(ROOT, "results", "demo-rehearsal", `browser-check-${[DATE, ...PARTS].join("-")}.json`);
const REC = path.join(ROOT, "index", "demo-recording");
const SIZE = { width: 1440, height: 900 };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const round = (v) => Math.round(v * 100) / 100;
const report = { date: DATE, browser: null, server: [], videos: [], questions: [], demo_steps: [], kill_restart: null,
  external_requests: [], page_errors: [], failures: [] };
const save = () => fs.writeFileSync(OUT, JSON.stringify(report, null, 2) + "\n");
const fail = (what) => { report.failures.push(what); console.log("FAIL", what); };
const freeGb = () => round(require("os").freemem() / 2 ** 30);

let server = null;
async function health() {
  try { return await (await fetch(`${URL_}/api/health`, { signal: AbortSignal.timeout(3000) })).json(); }
  catch { return null; }
}
function listeners() {
  return execFileSync("netstat", ["-ano"]).toString().split("\n")
    .filter((l) => /:8000\s.*LISTENING/.test(l)).map((l) => Number(l.trim().split(/\s+/).pop()));
}
async function startServer() {
  if (listeners().length) throw new Error("port 8000 is already in use");
  const entry = { free_gb_at_start: freeGb() };
  const started = Date.now();
  const log = fs.openSync(path.join(REC, "server.log"), "a");
  server = spawn("powershell.exe", ["-NoProfile", "-ExecutionPolicy", "Bypass", "-File", path.join(ROOT, "run_demo.ps1")],
    { cwd: ROOT, stdio: ["ignore", log, log] });
  while (Date.now() - started < 420000) {
    const h = await health();
    if (h && h.state === "ready") {
      entry.ready_after_s = round((Date.now() - started) / 1000);
      report.server.push(entry);
      console.log("server ready after", entry.ready_after_s, "s");
      return;
    }
    if (h && h.state === "error") throw new Error(`server error: ${h.message}`);
    if (server.exitCode !== null) throw new Error("server exited during start");
    await sleep(1000);
  }
  throw new Error("server not ready after 420 s");
}
async function stopServer() {
  if (server) { try { execFileSync("taskkill", ["/T", "/F", "/PID", String(server.pid)], { stdio: "ignore" }); } catch {} }
  server = null;
  for (const pid of listeners()) { try { execFileSync("taskkill", ["/T", "/F", "/PID", String(pid)], { stdio: "ignore" }); } catch {} }
  await sleep(1500);
}

function watch(page) {
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (/^https?:$/.test(u.protocol) && u.hostname !== "127.0.0.1" && !report.external_requests.includes(u.host))
      report.external_requests.push(u.host);
  });
  page.on("pageerror", (e) => report.page_errors.push(String(e).slice(0, 300)));
}
async function open(context) {
  const page = await context.newPage();
  watch(page);
  await page.goto(URL_);
  await page.locator('[role=radio]').first().waitFor({ timeout: 60000 });
  await page.evaluate(() => {
    const v = document.querySelector("video");
    v.addEventListener("seeked", () => { window.__seeked = v.currentTime; });
  });
  return page;
}
async function chooseVideo(page, title) {
  await page.locator("[role=radio]").filter({ has: page.getByText(title, { exact: true }) }).click();
}
async function ask(page, question, pace = 0) {
  await page.evaluate(() => window.scrollTo(0, 0));
  const box = page.locator("#question");
  await box.fill("");
  if (pace) await box.pressSequentially(question, { delay: pace }); else await box.fill(question);
  const [response] = await Promise.all([
    page.waitForResponse((r) => r.url().endsWith("/api/search"), { timeout: 90000 }),
    box.press("Enter"),
  ]);
  const data = await response.json();
  if (!response.ok()) throw new Error(`search returned ${response.status()}`);
  if (data.results.length) await page.locator('article[aria-label^="Result 1,"]').waitFor({ timeout: 15000 });
  return data;
}
// Waiting for the seek first stops an earlier "Moment finished" label from counting.
async function playFirstCard(page) {
  await page.evaluate(() => { window.__seeked = null; });
  await page.locator('article[aria-label^="Result 1,"]').getByRole("button", { name: /^Play \d/ }).click();
  await page.waitForFunction(() => window.__seeked !== null, null, { timeout: 45000 });
}
async function playFirst(page, result) {
  await playFirstCard(page);
  await page.getByText("Moment finished").waitFor({ timeout: (result.end_s - result.start_s) * 1000 + 45000 });
  const seen = await page.evaluate(() => ({ seeked: window.__seeked, t: document.querySelector("video").currentTime,
    paused: document.querySelector("video").paused }));
  return { start_offset_s: seen.seeked === null ? null : round(seen.seeked - result.start_s),
    stop_offset_s: round(seen.t - result.end_s), paused: seen.paused };
}
async function thumbnailLoads(page) {
  const img = page.locator('article[aria-label^="Result 1,"] figure img');
  if (!(await img.count())) return null;
  await img.scrollIntoViewIfNeeded();
  return img.evaluate((e) => e.decode().then(() => e.naturalWidth > 0, () => false));
}

async function checks(browser) {
  const context = await browser.newContext({ viewport: SIZE });
  const page = await open(context);
  const videos = await (await fetch(`${URL_}/api/videos`)).json();
  report.upload_mode = (await health()).upload_mode;
  report.sidebar_upload_text = (await page.locator("aside section").first().innerText())
    .split("\n").filter((l) => /upload/i.test(l)).join(" | ");
  for (const v of videos) {
    const played = await page.evaluate(async (url) => {
      const el = document.createElement("video");
      el.muted = true; el.src = url; document.body.appendChild(el);
      try {
        await el.play();
        await new Promise((r) => setTimeout(r, 1500));
        return { ok: !el.error && el.currentTime > 0.5, reached_s: el.currentTime };
      } catch (e) { return { ok: false, error: String(e) }; } finally { el.remove(); }
    }, v.playback_url);
    report.videos.push({ id: v.id, has_speech: v.has_speech, plays_from_start: played.ok });
    if (!played.ok) fail(`${v.id}: did not play from the start`);
  }
  for (const v of videos) {
    await chooseVideo(page, v.title);
    for (const question of v.example_questions) {
      const row = { video: v.id, question };
      try {
        const data = await ask(page, question);
        const first = data.results[0];
        Object.assign(row, { results: data.results.length, route: data.route.used, route_note: data.route.note,
          band: first && first.band, first_window_s: first && [round(first.start_s), round(first.end_s)],
          took_ms: Math.round(data.took_ms) });
        if (data.results.length < 1 || data.results.length > 5) fail(`${v.id}: ${data.results.length} cards`);
        if (data.route.note) row.note_shown = await page.getByText(data.route.note).first().isVisible();
        if (first) {
          row.thumbnail_loads = await thumbnailLoads(page);
          Object.assign(row, await playFirst(page, first));
          await page.locator('article[aria-label^="Result 1,"]').getByRole("button", { name: "Diagnostics" }).click();
          row.diagnostics_open = await page.locator('article[aria-label^="Result 1,"]').getByText("confidence_raw").isVisible();
          if (row.thumbnail_loads === false) fail(`${v.id}: thumbnail: ${question}`);
          if (row.start_offset_s === null || Math.abs(row.start_offset_s) > 0.3) fail(`${v.id}: start: ${question}`);
          if (Math.abs(row.stop_offset_s) > 0.3 || !row.paused) fail(`${v.id}: stop: ${question}`);
          if (!row.diagnostics_open) fail(`${v.id}: diagnostics: ${question}`);
          if (row.note_shown === false) fail(`${v.id}: route note hidden: ${question}`);
        }
      } catch (e) { row.error = String(e).slice(0, 200); fail(`${v.id}: ${question}: ${row.error}`); }
      report.questions.push(row);
      console.log(report.questions.length, v.id, row.results, row.band, row.start_offset_s, row.stop_offset_s);
      save();
    }
  }
  await context.close();
}

async function killAndRestart(browser) {
  const context = await browser.newContext({ viewport: SIZE });
  const page = await open(context);
  const videos = await (await fetch(`${URL_}/api/videos`)).json();
  await ask(page, videos[0].example_questions[0]);
  await stopServer();
  const banner = page.getByText("The search service is offline");
  const out = { banner_after_kill: false, retry_button: false, search_after_restart: false };
  try {
    await banner.waitFor({ timeout: 30000 });
    out.banner_after_kill = true;
    out.retry_button = await page.getByRole("button", { name: "Retry" }).isVisible();
    await startServer();
    // The page also reconnects by itself, so the button may vanish before the click.
    await page.getByRole("button", { name: "Retry" }).click({ timeout: 3000 }).catch(() => {});
    await banner.waitFor({ state: "hidden", timeout: 30000 });
    out.search_after_restart = (await ask(page, videos[0].example_questions[0])).results.length > 0;
  } catch (e) { out.error = String(e).slice(0, 200); }
  report.kill_restart = out;
  if (!out.banner_after_kill || !out.retry_button || !out.search_after_restart) fail("kill and restart");
  save();
  await context.close();
  if (!server) await startServer();
}

async function record(browser) {
  const context = await browser.newContext({ viewport: SIZE, recordVideo: { dir: REC, size: SIZE } });
  const page = await open(context);
  const videos = await (await fetch(`${URL_}/api/videos`)).json();
  const variants = await (await fetch(`${URL_}/api/variants`)).json();
  const title = (id) => videos.find((v) => v.id.includes(id)).title;
  const caption = (text) => page.evaluate((t) => {
    let d = document.getElementById("__caption");
    if (!d) {
      d = document.createElement("div"); d.id = "__caption";
      d.style.cssText = "position:fixed;left:50%;bottom:16px;transform:translateX(-50%);z-index:9999;max-width:80%;" +
        "padding:10px 18px;border-radius:10px;background:#000d;color:#fff;font:15px/1.4 system-ui;text-align:center;pointer-events:none";
      document.body.appendChild(d);
    }
    d.textContent = t;
  }, text);
  const showPlayer = () => page.evaluate(() => window.scrollTo({ top: 0, behavior: "smooth" }));
  const showResults = () => page.locator('article[aria-label^="Result 1,"]').evaluate((e) =>
    e.scrollIntoView({ block: "center", behavior: "smooth" }));
  const steps = [
    ["chomsky", "What was the agreement between Gorbachev and the US about NATO?", "A Strong badge does not mean a complete answer: playback stops, then Continue playing", true],
    ["goodall", "What happened when she began studying chimpanzees in 1960?", "The second result mostly repeats the first: a known weakness", false],
    ["lacemaking", "When does she hold up a piece of cream-coloured lace?", "A picture question is searched in the video frames (selected example)", false],
    ["lacemaking", "When does the narrator explain the price of the lace?", "This video has no speech: only the picture is searched", false],
    ["origami", "When does he stir a cup of tea?", "Nothing here shows tea: the demo still returns moments and marks them Weak", false],
    ["goodall", "What happened when she began studying chimpanzees in 1960?", "The same question with the baseline variant: longer windows", false, "baseline"],
  ];
  await caption("Backup demo recording. No sound. Automated browser run on development videos; answers are not verified.");
  await sleep(5000);
  for (let i = 0; i < steps.length; i += 1) {
    const [id, question, point, carryOn, variant] = steps[i];
    const row = { step: i + 1, video_title: title(id), question, variant: variant || "candidate" };
    try {
      await caption(`Step ${i + 1} of ${steps.length}. ${point}. (No sound.)`);
      await page.evaluate(() => window.scrollTo(0, 0));
      await chooseVideo(page, row.video_title);
      if (variant) {
        const label = variants.find((v) => v.key === variant).label;
        await page.getByRole("button", { name: "Developer" }).click();
        await page.getByRole("menuitemradio").filter({ has: page.getByText(label, { exact: true }) }).click();
      }
      await sleep(1500);
      const data = await ask(page, question, 35);
      const first = data.results[0];
      Object.assign(row, { variant_used: data.variant.key, route_note: data.route.note, band: first.band,
        first_window_s: [round(first.start_s), round(first.end_s)] });
      await showResults();
      await sleep(5000);
      // The baseline window can be minutes long: show its card without playing it through.
      if (!variant && first.end_s - first.start_s <= 40) {
        await playFirstCard(page);
        await showPlayer();
        await page.getByText("Moment finished").waitFor({ timeout: 90000 });
        await sleep(2500);
        if (carryOn) {
          await showResults();
          await sleep(1000);
          await page.getByRole("button", { name: "Continue playing" }).click();
          await showPlayer();
          await sleep(9000);
          await page.locator("[data-player-toggle]").click();
          await sleep(1500);
        }
      }
      if (i === 1) {
        await page.locator('article[aria-label^="Result 2,"]').evaluate((e) => e.scrollIntoView({ block: "center", behavior: "smooth" }));
        await sleep(5000);
      }
      if (i === 2) {
        const card = page.locator('article[aria-label^="Result 1,"]');
        await card.getByRole("button", { name: "Diagnostics" }).click();
        await card.getByText("confidence_raw").scrollIntoViewIfNeeded();
        await sleep(5000);
      }
      if (i >= 3) { await page.evaluate(() => window.scrollTo({ top: 250, behavior: "smooth" })); await sleep(5000); }
    } catch (e) { row.error = String(e).slice(0, 200); fail(`demo step ${i + 1}: ${row.error}`); }
    report.demo_steps.push(row);
    console.log("step", i + 1, row.error || "ok");
    save();
  }
  await caption("End. On six held-out videos the baseline system matched 0 of 24 labeled moments with its first result.");
  await sleep(6000);
  const video = page.video();
  await context.close();
  const target = path.join(REC, `backup-demo-${DATE}.webm`);
  await video.saveAs(target);
  await video.delete();
  report.recording = path.relative(ROOT, target).replace(/\\/g, "/");
}

(async () => {
  fs.mkdirSync(REC, { recursive: true });
  const wanted = (name) => !PARTS.length || PARTS.includes(name);
  const recording = path.join(REC, `backup-demo-${DATE}.webm`);
  for (const file of [OUT, ...(wanted("record") ? [recording] : [])])
    if (fs.existsSync(file)) throw new Error(`${file} already exists; move it before running again`);
  let browser = null;
  try {
    await startServer();
    browser = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
    report.browser = `Chrome ${browser.version()}, headless, ${SIZE.width}x${SIZE.height}`;
    // Record first, while only the server has been warmed up, as in a real demonstration.
    if (wanted("record")) await record(browser);
    if (wanted("checks")) await checks(browser);
    if (wanted("kill")) await killAndRestart(browser);
  } catch (e) {
    fail(String(e).slice(0, 300));
    process.exitCode = 1;
  } finally {
    if (browser) await browser.close();
    await stopServer();
    report.port_8000_free_at_end = listeners().length === 0;
    save();
    console.log("failures:", report.failures.length, "port free:", report.port_8000_free_at_end);
  }
})();
