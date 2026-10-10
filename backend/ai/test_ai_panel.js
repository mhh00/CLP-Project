// Fast logic tests for the AI Severity panel (fake DOM, no dependencies).
//   node backend/ai/test_ai_panel.js
// The realistic version (real page + real server) is ui_browser_test.py.
const fs = require("fs");
const path = require("path");
const assert = require("assert");

const src = fs.readFileSync(path.join(__dirname, "../../frontend/script-ticket.js"), "utf8").replace(/\r\n/g, "\n");
const start = src.indexOf("const AI_SEVERITIES");
const marker = src.indexOf("TICKET DETAILS\n", start);
assert(start > -1 && marker > start, "AI panel code not found in script-ticket.js");
const fnSrc = src.slice(start, src.lastIndexOf("/*", marker));

const IDS = ["aiSeverityPanel", "aiSeverityBadge", "aiConfidence", "aiModelVersion", "aiAssessmentUnavailable", "aiRunRow",
  "aiRunButton", "aiReviewNote", "aiOverrideNote", "aiHazardNote", "aiFeedbackRow", "aiCorrectButton", "aiIncorrectButton",
  "aiCorrectionRow", "aiCorrectionPriority", "aiSubmitCorrectionButton", "aiReviewedNote", "aiAssessmentMessage"];

function setup() {
  const dom = Object.fromEntries(IDS.map(id => [id, { hidden: true, textContent: "", className: "", disabled: false, value: "", onclick: null }]));
  const help = { textContent: "" };
  dom.aiFeedbackRow.querySelector = () => help;
  const calls = { api: [], rendered: 0 };
  const env = {
    document: { getElementById: id => dom[id] || null },
    apiRequest: async (url, opts) => { calls.api.push({ url, opts, body: opts && opts.body ? JSON.parse(opts.body) : null }); if (env.fail) throw new Error(env.fail); return {}; },
    renderTicketDetails: async () => { calls.rendered++; },
    fail: null,
  };
  const api = new Function("env", `
    const { document, apiRequest, renderTicketDetails } = env;
    ${fnSrc}
    return { renderAISeverity, runAIAssessment };`)(env);
  return { dom, help, calls, env, render: api.renderAISeverity };
}

let n = 0;
const ok = (name, cond) => { assert(cond, name); console.log("[PASS] " + name); n++; };
const ticket = (over = {}, ai = {}) => ({
  id: "TKT-AB 12", priority: "High", canConfirmPriority: true, canRunAIAssessment: true, priorityReviewed: false, isClosed: false,
  aiSetInitialPriority: true, history: [],
  aiPrediction: { severity: "High", confidence: 0.52, needsReview: true, safetyHazard: false, modelVersion: "m1", ...ai }, ...over });

(async () => {
  // visibility
  let t = setup(); t.render({ id: "X", priority: "Low" });
  ok("panel hidden when the API omitted aiPrediction (no ai.view)", t.dom.aiSeverityPanel.hidden === true);

  t = setup(); t.render(ticket({}, { severity: "<img onerror=x>" }));
  ok("unknown severity is never rendered as an assessment", t.dom.aiSeverityBadge.textContent === "Unavailable");

  t = setup(); t.render(ticket());
  ok("assessment shown: badge, confidence, model version",
     t.dom.aiSeverityBadge.textContent === "High" && t.dom.aiConfidence.textContent.includes("52.0%") && t.dom.aiModelVersion.textContent === "m1");
  ok("low-confidence note shown", t.dom.aiReviewNote.hidden === false);
  ok("hazard note hidden for ordinary tickets", t.dom.aiHazardNote.hidden === true);
  ok("no status message on a fresh panel", t.dom.aiAssessmentMessage.hidden === true);

  t = setup(); t.render(ticket({}, { safetyHazard: true }));
  ok("physical-hazard notice shown", t.dom.aiHazardNote.hidden === false);

  // unavailable state + run button
  t = setup(); t.render({ id: "TKT-1", priority: "Medium", aiPrediction: null, canRunAIAssessment: true });
  ok("no assessment: panel shows Unavailable with a Run button", t.dom.aiSeverityBadge.textContent === "Unavailable" && t.dom.aiRunRow.hidden === false);
  ok("no assessment: feedback buttons hidden", t.dom.aiFeedbackRow.hidden === true);
  await t.dom.aiRunButton.onclick();
  ok("Run posts to /ai-assess and reloads", t.calls.api[0].url === "/api/tickets/TKT-1/ai-assess" && t.calls.api[0].opts.method === "POST" && t.calls.rendered === 1);

  t = setup(); t.env.fail = "The AI assessment could not be generated."; t.render({ id: "TKT-1", priority: "Medium", aiPrediction: null, canRunAIAssessment: true });
  await t.dom.aiRunButton.onclick();
  ok("failed run shows the message and re-enables the button", t.dom.aiAssessmentMessage.textContent.includes("could not be generated") && t.dom.aiRunButton.disabled === false && t.calls.rendered === 0);

  t = setup(); t.render({ id: "TKT-1", priority: "Medium", aiPrediction: null, canRunAIAssessment: false });
  ok("Run button hidden without permission", t.dom.aiRunRow.hidden === true);

  // feedback buttons
  t = setup(); t.render(ticket({}, { severity: "High" }));
  ok("Correct + Incorrect offered when priority equals the AI", t.dom.aiFeedbackRow.hidden === false && t.dom.aiCorrectButton.hidden === false);

  t = setup(); t.render(ticket({ priority: "Low" }));
  ok("Correct is hidden when priority differs from the AI (it would be refused)", t.dom.aiCorrectButton.hidden === true && t.dom.aiIncorrectButton.hidden === false);
  ok("help text explains the mismatch", t.help.textContent.includes("differs from the AI (High)"));
  t.dom.aiIncorrectButton.onclick();
  ok("Incorrect pre-selects the staff priority", t.dom.aiCorrectionRow.hidden === false && t.dom.aiCorrectionPriority.value === "Low");

  t = setup(); t.render(ticket({ priority: "Medium", aiSetInitialPriority: false }));
  ok("late assessment: note does not claim an 'original AI severity'", t.dom.aiOverrideNote.textContent.includes("before the AI assessed") && t.dom.aiOverrideNote.hidden === false);
  t = setup(); t.render(ticket({ priority: "Medium", aiSetInitialPriority: true }));
  ok("normal ticket: original-AI wording kept", t.dom.aiOverrideNote.textContent.includes("original AI severity"));

  t = setup(); t.render(ticket({ isClosed: true }));
  ok("closed ticket: help text says the priority will not change", t.help.textContent.includes("closed") && t.dom.aiFeedbackRow.hidden === false);

  t = setup(); t.render(ticket({ priorityReviewed: true }));
  ok("reviewed ticket: feedback hidden, reviewed note shown", t.dom.aiFeedbackRow.hidden === true && t.dom.aiReviewedNote.hidden === false);
  t = setup(); t.render(ticket({ history: [{ action: "AI Feedback Correct" }] }));
  ok("review detected from history too", t.dom.aiFeedbackRow.hidden === true);
  t = setup(); t.render(ticket({ canConfirmPriority: false }));
  ok("no feedback buttons without permission", t.dom.aiFeedbackRow.hidden === true);

  // actions
  t = setup(); t.render(ticket());
  await t.dom.aiCorrectButton.onclick();
  ok("Correct posts feedback=correct to the encoded URL",
     t.calls.api[0].url === "/api/tickets/TKT-AB%2012/ai-feedback" && t.calls.api[0].body.feedback === "correct" && t.calls.rendered === 1);

  t = setup(); t.render(ticket());
  t.dom.aiIncorrectButton.onclick();
  await t.dom.aiSubmitCorrectionButton.onclick();
  ok("saving with nothing selected shows a message and sends nothing", t.dom.aiAssessmentMessage.textContent === "Choose the correct priority." && t.calls.api.length === 0);
  await t.dom.aiSubmitCorrectionButton.onclick();
  ok("repeating it replaces the message (never stacks)", t.dom.aiAssessmentMessage.textContent === "Choose the correct priority.");
  t.dom.aiCorrectionPriority.value = "High";
  await t.dom.aiSubmitCorrectionButton.onclick();
  ok("choosing the AI's own priority is refused", t.dom.aiAssessmentMessage.textContent.includes("different from the AI") && t.calls.api.length === 0);
  t.dom.aiCorrectionPriority.value = "Low";
  await t.dom.aiSubmitCorrectionButton.onclick();
  ok("valid correction posts incorrect + corrected_priority",
     t.calls.api[0].body.feedback === "incorrect" && t.calls.api[0].body.corrected_priority === "Low" && t.calls.rendered === 1);

  t = setup(); t.env.fail = "AI feedback has already been recorded for this ticket."; t.render(ticket());
  await t.dom.aiCorrectButton.onclick();
  ok("server error is shown in the panel and buttons are re-enabled",
     t.dom.aiAssessmentMessage.textContent.includes("already been recorded") && t.dom.aiCorrectButton.disabled === false && t.calls.rendered === 0);

  t = setup(); t.render(ticket());
  t.dom.aiAssessmentMessage.textContent = "old error"; t.dom.aiAssessmentMessage.hidden = false;
  t.render(ticket({ priorityReviewed: true }));
  ok("re-rendering clears any stale message", t.dom.aiAssessmentMessage.hidden === true && t.dom.aiAssessmentMessage.textContent === "");

  console.log(`\n${n} panel tests passed`);
})().catch(e => { console.error("FAILED:", e.message); process.exit(1); });
