// Tests the AI Severity panel + "Confirm priority" button with a fake DOM.
//   node backend/ai/test_ai_panel.js
const fs = require("fs");
const path = require("path");
const assert = require("assert");

const src = fs.readFileSync(path.join(__dirname, "../../frontend/script-ticket.js"), "utf8").replace(/\r\n/g, "\n");
const start = src.indexOf("function renderAISeverity");
const marker = src.indexOf("TICKET DETAILS", start);
const end = src.lastIndexOf("/*", marker);
assert(start > -1 && end > start, "panel functions not found in script-ticket.js");
const fnSrc = src.slice(start, end);

function el() { return { hidden: true, textContent: "", className: "", disabled: false, onclick: null }; }

function setup() {
  const ids = ["aiSeverityPanel", "aiSeverityBadge", "aiConfidence", "aiReviewNote", "aiOverrideNote",
               "aiHazardNote", "aiConfirmRow", "aiConfirmButton", "aiConfirmMessage", "aiReviewedNote"];
  const dom = Object.fromEntries(ids.map(i => [i, el()]));
  const calls = { api: [], rendered: 0 };
  const env = {
    document: { getElementById: id => dom[id] || null },
    apiRequest: async (url, opts) => { calls.api.push({ url, opts }); if (env.fail) throw new Error("server said no"); return {}; },
    renderTicketDetails: async () => { calls.rendered++; },
    fail: false,
  };
  const fn = new Function("env", `
    const { document, apiRequest, renderTicketDetails } = env;
    ${fnSrc}
    return { renderAISeverity };`)(env);
  return { dom, calls, env, render: fn.renderAISeverity };
}

let n = 0;
const ok = (name, cond) => { assert(cond, name); console.log("[PASS] " + name); n++; };
const staffTicket = (over = {}, ai = {}) => ({
  id: "TKT-AB 12", priority: "High", canConfirmPriority: true, priorityReviewed: false,
  aiPrediction: { severity: "High", confidence: 0.52, needsReview: true, safetyHazard: false, ...ai }, ...over });

(async () => {
  let t = setup(); t.render({ id: "X", priority: "Low" });
  ok("panel hidden without a prediction", t.dom.aiSeverityPanel.hidden === true);

  t = setup(); t.render(staffTicket({}, { severity: "<img onerror=x>" }));
  ok("panel hidden for unknown severity values", t.dom.aiSeverityPanel.hidden === true);

  t = setup(); t.render(staffTicket());
  ok("panel shown with severity badge", t.dom.aiSeverityPanel.hidden === false && t.dom.aiSeverityBadge.textContent === "High");
  ok("low-confidence note shown when needsReview", t.dom.aiReviewNote.hidden === false);
  ok("hazard note hidden for ordinary tickets", t.dom.aiHazardNote.hidden === true);
  ok("confirm button shown to staff on unreviewed ticket", t.dom.aiConfirmRow.hidden === false);
  ok("reviewed note hidden before review", t.dom.aiReviewedNote.hidden === true);

  t = setup(); t.render(staffTicket({}, { safetyHazard: true }));
  ok("physical-hazard notice shown", t.dom.aiHazardNote.hidden === false);

  t = setup(); t.render(staffTicket({ priorityReviewed: true }));
  ok("confirm button hidden once reviewed", t.dom.aiConfirmRow.hidden === true);
  ok("reviewed note shown once reviewed", t.dom.aiReviewedNote.hidden === false);

  t = setup(); t.render(staffTicket({ canConfirmPriority: false }));
  ok("confirm button hidden without permission", t.dom.aiConfirmRow.hidden === true);

  t = setup(); t.render(staffTicket());
  await t.dom.aiConfirmButton.onclick();
  const call = t.calls.api[0];
  ok("confirm sends PATCH to the encoded ticket URL", call.url === "/api/tickets/TKT-AB%2012" && call.opts.method === "PATCH");
  ok("confirm sends the CURRENT priority + confirm flag",
     JSON.stringify(JSON.parse(call.opts.body)) === JSON.stringify({ priority: "High", confirm_priority: true }));
  ok("ticket is reloaded after confirming", t.calls.rendered === 1);

  t = setup(); t.env.fail = true; t.render(staffTicket());
  await t.dom.aiConfirmButton.onclick();
  ok("failure re-enables the button", t.dom.aiConfirmButton.disabled === false);
  ok("failure shows the error text (textContent)", t.dom.aiConfirmMessage.hidden === false && t.dom.aiConfirmMessage.textContent === "server said no");
  ok("failed confirm does not reload", t.calls.rendered === 0);

  console.log(`\n${n} panel tests passed`);
})().catch(e => { console.error("FAILED:", e.message); process.exit(1); });
