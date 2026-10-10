// Browser-level test of the AI Severity panel: the real HTML and scripts (in jsdom) talking to the real Flask app.
// Do not run directly: use  python ai/ui_browser_test.py
const { JSDOM, CookieJar, VirtualConsole } = require("jsdom");
const fs = require("fs"), assert = require("assert");
const BASE = process.env.BASE_URL;
const nums = JSON.parse(fs.readFileSync(process.env.NUMS_FILE, "utf8"));
const FLAG = process.env.AI_DOWN_FILE;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const errors = [];
let passed = 0;
const ok = (name, cond, extra) => { if (!cond) { console.log("[FAIL] " + name + (extra ? "  -> " + extra : "")); process.exitCode = 1; } else { console.log("[PASS] " + name); passed++; } };

async function login(user) {
  const jar = new CookieJar();
  const r = await fetch(BASE + "/api/auth/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username: user, password: "Passw0rd!x" }) });
  assert(r.ok, "login failed for " + user);
  for (const c of r.headers.getSetCookie()) jar.setCookieSync(c, BASE);
  return jar;
}
const api = (jar, method, url, body) => fetch(BASE + url, { method, headers: { "Content-Type": "application/json", Cookie: jar.getCookieStringSync(BASE) }, body: body ? JSON.stringify(body) : undefined }).then(async r => ({ status: r.status, json: await r.json().catch(() => ({})) }));

async function open(jar, number) {
  const vc = new VirtualConsole();
  vc.on("jsdomError", e => errors.push(e.detail && e.detail.message || e.message));
  const dom = await JSDOM.fromURL(`${BASE}/ticket-details.html?id=${number}`, {
    cookieJar: jar, runScripts: "dangerously", resources: "usable", pretendToBeVisual: true, virtualConsole: vc,
    beforeParse(w) {
      w.fetch = async (url, opts = {}) => {
        const abs = new URL(url, BASE).href;
        const res = await fetch(abs, { ...opts, headers: { ...(opts.headers || {}), Cookie: jar.getCookieStringSync(abs) }, redirect: "manual" });
        for (const c of res.headers.getSetCookie()) jar.setCookieSync(c, abs);
        return res;
      };
      w.scrollTo = () => {};
    },
  });
  const w = dom.window;
  for (let i = 0; i < 60; i++) { await sleep(100); const p = w.document.getElementById("aiSeverityPanel"); if (p && !p.hidden) break; }
  await sleep(400);
  return w;
}
const $ = (w, id) => w.document.getElementById(id);
const shown = (w, id) => { const e = $(w, id); return !!e && !e.hidden; };
const text = (w, id) => ($(w, id) ? $(w, id).textContent.trim() : "");
const messages = w => [...w.document.querySelectorAll("#aiSeverityPanel .ai-note")].filter(p => !p.hidden && p.textContent.trim() && (p.id === "aiAssessmentMessage" || !p.id)).map(p => p.textContent.trim());
async function waitFor(fn, ms = 4000) { const t = Date.now(); while (Date.now() - t < ms) { if (await fn()) return true; await sleep(100); } return false; }
async function createTicket(jar, title, description) {
  const fd = new FormData(); fd.append("title", title); fd.append("description", description); fd.append("category", "Hardware");
  const r = await fetch(BASE + "/api/tickets", { method: "POST", headers: { Cookie: jar.getCookieStringSync(BASE) }, body: fd });
  const j = await r.json(); assert(r.status === 201, "create failed " + JSON.stringify(j));
  return (j.ticket && (j.ticket.id || j.ticket.ticketNumber)) || j.ticketNumber || j.id;
}

(async () => {
  const staff = await login("agent"), emp = await login("emp");

  // ---- S0: normal view
  let w = await open(staff, nums["Printer jam"]);
  ok("panel shows the AI severity and confidence", shown(w, "aiSeverityPanel") && text(w, "aiSeverityBadge") === "Low" && /% confidence/.test(text(w, "aiConfidence")));
  ok("Correct and Incorrect are offered when priority matches the AI", shown(w, "aiCorrectButton") && shown(w, "aiIncorrectButton"));
  ok("no message is shown on a fresh panel", !shown(w, "aiAssessmentMessage"));
  ok("override note hidden when priority equals AI", !shown(w, "aiOverrideNote"));

  // ---- S1: Correct
  $(w, "aiCorrectButton").click();
  ok("Correct is recorded: reviewed note shown, feedback buttons hidden", await waitFor(() => shown(w, "aiReviewedNote") && !shown(w, "aiFeedbackRow")));
  ok("no error message after a successful Correct", messages(w).filter(m => !/already been recorded/.test(m)).length === 0, JSON.stringify(messages(w)));
  w.close();

  // ---- S2: Incorrect with validation errors; messages must not stack or linger
  w = await open(staff, nums["Wifi"]);
  const aiWifi = text(w, "aiSeverityBadge");
  $(w, "aiIncorrectButton").click();
  ok("Incorrect opens the priority selector", shown(w, "aiCorrectionRow"));
  $(w, "aiSubmitCorrectionButton").click(); $(w, "aiSubmitCorrectionButton").click();
  await sleep(200);
  ok("two empty saves show exactly ONE message (no stacking)", messages(w).length === 1 && messages(w)[0] === "Choose the correct priority.", JSON.stringify(messages(w)));
  $(w, "aiCorrectionPriority").value = aiWifi; $(w, "aiSubmitCorrectionButton").click(); await sleep(200);
  ok("choosing the AI's own priority replaces the message", messages(w).length === 1 && /different from the AI/.test(messages(w)[0]), JSON.stringify(messages(w)));
  const pick = aiWifi === "Low" ? "Medium" : "Low";
  $(w, "aiCorrectionPriority").value = pick; $(w, "aiSubmitCorrectionButton").click();
  ok("valid correction saves and shows the reviewed note", await waitFor(() => shown(w, "aiReviewedNote")));
  ok("old validation messages are gone after saving", messages(w).length === 0, JSON.stringify(messages(w)));
  const wifi = await api(staff, "GET", "/api/tickets/" + nums["Wifi"]);
  ok("the corrected priority is stored", wifi.json.ticket.priority === pick, wifi.json.ticket.priority);
  w.close();

  // ---- S3: assessed after creation (AI failed at creation, priority fell back to Medium)
  w = await open(staff, nums["NoAI"]);
  const noai = (await api(staff, "GET", "/api/tickets/" + nums["NoAI"])).json.ticket;
  ok("late assessment: API says the AI did not choose the priority", noai.aiSetInitialPriority === false, String(noai.aiSetInitialPriority));
  if (noai.priority !== noai.aiPrediction.severity) {
    ok("override note no longer claims an 'original AI severity'", shown(w, "aiOverrideNote") && /before the AI assessed/.test(text(w, "aiOverrideNote")), text(w, "aiOverrideNote"));
    ok("Correct is NOT offered when it cannot succeed", !shown(w, "aiCorrectButton") && shown(w, "aiIncorrectButton"));
    ok("help text explains the mismatch", /differs from the AI/.test(text(w, "aiFeedbackRow")), text(w, "aiFeedbackRow"));
    $(w, "aiIncorrectButton").click();
    ok("Incorrect pre-selects the staff priority", $(w, "aiCorrectionPriority").value === noai.priority, $(w, "aiCorrectionPriority").value);
  }
  w.close();

  // ---- S4: priority changed through the API first
  await api(staff, "PATCH", "/api/tickets/" + nums["Fire"], { priority: "Low" });
  w = await open(staff, nums["Fire"]);
  ok("after a manual priority change, Correct is hidden", !shown(w, "aiCorrectButton") && shown(w, "aiIncorrectButton"));
  ok("hazard notice shown for the fire ticket", shown(w, "aiHazardNote"));
  w.close();

  // ---- S5: resolved (closed) ticket
  await api(staff, "PATCH", "/api/tickets/" + nums["Third"], { status: "Resolved", comment: "done" });
  w = await open(staff, nums["Third"]);
  ok("closed ticket still offers feedback, with an honest explanation", shown(w, "aiFeedbackRow") && /closed/.test(text(w, "aiFeedbackRow")), text(w, "aiFeedbackRow"));
  const before = (await api(staff, "GET", "/api/tickets/" + nums["Third"])).json.ticket.priority;
  $(w, "aiIncorrectButton").click(); $(w, "aiCorrectionPriority").value = before === "Critical" ? "High" : "Critical"; $(w, "aiSubmitCorrectionButton").click();
  ok("feedback on a closed ticket is saved", await waitFor(() => shown(w, "aiReviewedNote")), JSON.stringify(messages(w)));
  const after = (await api(staff, "GET", "/api/tickets/" + nums["Third"])).json.ticket.priority;
  ok("...but the closed ticket's priority is NOT changed", after === before, `${before} -> ${after}`);
  w.close();

  // ---- S6: AI down at creation AND at view time -> Unavailable state, Run button, retry
  fs.writeFileSync(FLAG, "down");
  const downId = await createTicket(emp, "Mouse stuck", "the mouse pointer freezes sometimes");
  w = await open(staff, downId);
  ok("AI down: panel shows Unavailable", shown(w, "aiSeverityPanel") && text(w, "aiSeverityBadge") === "Unavailable");
  ok("AI down: a Run AI assessment button is offered", shown(w, "aiRunButton"));
  ok("AI down: no feedback buttons without an assessment", !shown(w, "aiFeedbackRow"));
  $(w, "aiRunButton").click();
  ok("AI down: running it shows the server's message", await waitFor(() => /could not be generated/i.test(text(w, "aiAssessmentMessage"))), text(w, "aiAssessmentMessage"));
  ok("AI down: the button is usable again", $(w, "aiRunButton").disabled === false);
  fs.unlinkSync(FLAG);
  $(w, "aiRunButton").click();
  ok("AI back up: Run produces an assessment and the panel updates", await waitFor(() => AI_OK(w)), text(w, "aiSeverityBadge"));
  ok("...and the old error message is gone", !shown(w, "aiAssessmentMessage"), text(w, "aiAssessmentMessage"));
  w.close();

  // ---- S7: employees never see the panel
  w = await open(emp, nums["Printer jam"]);
  ok("employee does not see the AI panel", !shown(w, "aiSeverityPanel"));
  w.close();

  const real = [...new Set(errors)].filter(e => !/fonts\.googleapis/.test(e));
  ok("no script errors on any page", real.length === 0, JSON.stringify(real.slice(0, 3)));
  console.log(`\n${passed} browser checks passed`);
  process.exit(process.exitCode || 0);
})().catch(e => { console.error("CRASH:", e); process.exit(1); });
function AI_OK(w) { return ["Low", "Medium", "High", "Critical"].includes(text(w, "aiSeverityBadge")); }
