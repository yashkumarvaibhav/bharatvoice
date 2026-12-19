// AU Voice Assist — submission deck v2 (consulting style). Build: NODE_PATH=<node_modules with pptxgenjs> PPTX_SKILL=<dir with scripts/apply_theme.js> node deck/v2/build.js
const path = require("path");
const pptxgen = require("pptxgenjs");
const SKILL = process.env.PPTX_SKILL;
const { applyTheme } = require(path.join(SKILL, "scripts/apply_theme.js"));
const IMG = path.join(__dirname, "img");  // screenshots: local browser captures (SIMULATED)
const OUT = process.argv[2] || path.join(__dirname, "..", "AU-Voice-Assist.pptx");

const HEX = {
  ink: "1E1433", violet: "4B2A7B", orange: "D9541E", lav: "9C86C4", lav2: "DCD2EC",
  tint: "F4F1F8", muted: "6E6780", rule: "DAD5E3", white: "FFFFFF", grey: "B8B3C2",
};
const THEME = {
  name: "AU Voice Assist", headFontFace: "Cambria", bodyFontFace: "Arial",
  colors: {
    dk1: HEX.ink, lt1: HEX.white, dk2: HEX.violet, lt2: HEX.tint,
    accent1: HEX.violet, accent2: HEX.orange, accent3: HEX.lav, accent4: HEX.muted,
    accent5: HEX.rule, accent6: HEX.lav2, hlink: HEX.violet, folHlink: HEX.muted,
  },
};

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
pres.title = "AU Voice Assist | Multilingual inbound banking";
pres.author = "Yash Kumar Vaibhav";
pres.company = "IIIT Delhi · Team GitBooster";
const C = pres.SchemeColor;
const HEAD = "+mj-lt", BODY = "+mn-lt";

// ---------- layouts ----------
pres.defineSlideMaster({
  title: "CONTENT",
  background: { color: HEX.white },
  objects: [
    { placeholder: { options: { name: "tracker", type: "body", x: 0.6, y: 0.4, w: 12.1, h: 0.3, fontSize: 10, bold: true, color: C.accent1, charSpacing: 2, margin: 0, valign: "top", bullet: false }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.72, w: 12.1, h: 1.1, fontSize: 26, color: C.text1, margin: 0, valign: "top", align: "left" }, text: "" } },
    { placeholder: { options: { name: "source", type: "body", x: 0.6, y: 6.9, w: 11.2, h: 0.3, fontSize: 10, color: C.accent4, margin: 0, valign: "top", bullet: false }, text: "" } },
  ],
  slideNumber: { x: 12.25, y: 6.9, w: 0.45, h: 0.3, fontSize: 10, color: HEX.muted, align: "right" },
});
pres.defineSlideMaster({ title: "DARK", background: { color: HEX.ink }, objects: [] });

// ---------- helpers ----------
let section = "";
function sec(title) { section = title; pres.addSection({ title }); }
function T(s, text, o) {
  s.addText(text, Object.assign({ isTextBox: true, margin: 0, fontSize: 14, color: C.text1, valign: "top", fontFace: BODY }, o));
}
function content(tracker, title, source, notes) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(tracker.toUpperCase(), { placeholder: "tracker" });
  s.addText(title, { placeholder: "title" });
  if (source) s.addText(source, { placeholder: "source" });
  if (notes) s.addNotes(notes);
  return s;
}
function rect(s, x, y, w, h, fill, name, extra) {
  s.addShape(pres.shapes.RECTANGLE, Object.assign({ x, y, w, h, fill: { color: fill }, line: { type: "none" }, objectName: name }, extra || {}));
}
function num(s, x, y, n, d, fill) {
  d = d || 0.46;
  s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: fill || C.accent1 }, line: { type: "none" }, objectName: "step " + n });
  T(s, String(n), { x, y, w: d, h: d, fontSize: 15, bold: true, color: C.background1, align: "center", valign: "middle" });
}
function kpi(s, x, y, w, h, big, label, accent) {
  rect(s, x, y, w, h, C.background2, "kpi " + big);
  T(s, big, { x: x + 0.25, y: y + 0.2, w: w - 0.5, h: 0.8, fontSize: 40, fontFace: HEAD, color: accent ? C.accent2 : C.accent1 });
  T(s, label, { x: x + 0.25, y: y + 1.05, w: w - 0.5, h: h - 1.2, fontSize: 13 });
}
function img(s, file, x, y, h, wpx, hpx, extra) {
  const w = h * wpx / hpx;
  s.addImage(Object.assign({ path: path.join(IMG, file), x, y, w, h, altText: file }, extra || {}));
  return w;
}
const chartBase = () => ({
  showLegend: false, showTitle: false,
  catAxisLabelFontFace: BODY, catAxisLabelFontSize: 12, catAxisLabelColor: HEX.ink,
  valAxisLabelFontFace: BODY, valAxisLabelFontSize: 11, valAxisLabelColor: HEX.muted,
  dataLabelFontFace: BODY, dataLabelFontSize: 12, dataLabelColor: HEX.ink,
  valGridLine: { style: "none" }, catGridLine: { style: "none" },
  catAxisLineShow: true, catAxisLineColor: HEX.rule, valAxisHidden: true,
  showValue: true, dataLabelPosition: "outEnd",
});

// =====================================================================
sec("Overview");
// 1 · Cover
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: section });
  T(s, "AUREKA  ·  USE CASE 3  ·  PROTOTYPE PHASE", { x: 0.8, y: 0.9, w: 8, h: 0.35, fontSize: 12, bold: true, color: "B9A6D6", charSpacing: 3 });
  T(s, "AU Voice Assist", { x: 0.8, y: 1.85, w: 8.2, h: 1.0, fontSize: 48, fontFace: HEAD, color: C.background1 });
  T(s, "A multilingual inbound voice agent that answers from the bank’s own documents and acts only with the caller’s proof",
    { x: 0.8, y: 3.05, w: 7.4, h: 1.3, fontSize: 20, color: "E6E0F0" });
  T(s, "Yash Kumar Vaibhav  ·  IIIT Delhi  ·  Team GitBooster", { x: 0.8, y: 5.55, w: 8, h: 0.35, fontSize: 14, bold: true, color: C.background1 });
  T(s, "December 2026  ·  Banking, identity verification and team queues are SIMULATED", { x: 0.8, y: 5.95, w: 8.2, h: 0.35, fontSize: 12, color: "B9A6D6" });
  img(s, "image-3-2-cut.png", 9.55, 0.75, 6.0, 344, 710);
  s.addNotes("I’m Yash Kumar Vaibhav from IIIT Delhi. AU Voice Assist lets a caller ask about a deposit, check a balance or block a card in their own language. It answers only from the bank’s documents, and it changes nothing without the caller’s proof and confirmation. Everything here uses synthetic data and a simulated bank.");
}

// 2 · Executive summary
{
  const s = content("Executive summary",
    "In typed replays the agent completed 92% of the organisers’ caller turns, with no disclosure or account change without proof",
    "Source: docs/EVALUATION.md, final build 1eb8f66 (19 Dec 2026); typed product path with a SIMULATED bank; weights from the UC3 brief, section 5",
    "Here is the evidence against each judging criterion. Customer experience: fewer turns than a phone menu in every demo journey, and 92 percent of the organisers’ caller turns completed. Multilingual: Hindi and English score the same on the organiser cases, and eight more languages work in a typed pilot. Banking outcome: no wrong figures in 160 graded answers. Security: no disclosure before verification, no change without confirmation, and 14 of 14 adversarial control cases. Latency: two seconds for a typed reply; end-to-end voice latency is still to be measured.");
  const rows = [
    ["Customer experience", "30%", "Fewer turns than a phone menu in all four demo journeys; 170 of 184 organiser caller turns fully completed (typed)", "7–8, 10"],
    ["Multilingual understanding", "20%", "English and Hindi both 83/90 on organiser turns; public answers 84–90% across English, Hindi and Hinglish; 8 regional languages in a typed pilot", "9–11"],
    ["Banking outcome", "20%", "Every loan, debit-control, relationship-summary and recommendation case passed; 0 wrong figures in 160 graded public answers", "10–11"],
    ["Security and controls", "15%", "0 disclosures before verification and 0 unconfirmed changes in 184 turns; 14/14 adversarial control cases passed", "5, 13"],
    ["Latency and reliability", "10%", "2.2 s median typed reply; first speech audio in 0.8 s; speech stops 0.10 s after an interruption; end-to-end voice latency not yet measured", "12"],
    ["Innovation and quality", "5%", "The model drafts, code decides: a rate executor, evidence checks and a separate control service the model cannot bypass", "4–6"],
  ];
  const hdr = { bold: true, fontSize: 11, color: HEX.muted, fontFace: BODY, charSpacing: 1, border: [{ type: "none" }, { type: "none" }, { pt: 1, color: HEX.ink }, { type: "none" }] };
  const line = { type: "solid", pt: 0.75, color: HEX.rule };
  const cell = (t, o) => ({ text: t, options: Object.assign({ fontSize: 13, color: HEX.ink, fontFace: BODY, valign: "middle", border: [{ type: "none" }, { type: "none" }, line, { type: "none" }] }, o || {}) });
  const data = [[{ text: "JUDGING CRITERION", options: hdr }, { text: "WEIGHT", options: Object.assign({}, hdr, { align: "center" }) }, { text: "EVIDENCE FROM THE PROTOTYPE", options: hdr }, { text: "SLIDES", options: Object.assign({}, hdr, { align: "center" }) }]]
    .concat(rows.map((r, k) => [cell(r[0], { bold: true }), cell(r[1], { align: "center", fontSize: 20, fontFace: HEAD, color: k === 0 ? HEX.orange : HEX.violet }), cell(r[2]), cell(r[3], { align: "center", color: HEX.muted })]));
  s.addTable(data, { x: 0.6, y: 2.05, w: 12.1, colW: [2.75, 1.05, 7.3, 1.0], rowH: [0.4, 0.72, 0.72, 0.72, 0.72, 0.72, 0.72], margin: [0.04, 0.1, 0.04, 0.0] });
}

// 3 · The challenge
{
  const s = content("The challenge",
    "Each request raises the bar the agent must clear: first evidence, then identity, then explicit consent",
    "Source: UC3 problem statement; organiser Test Cases.docx; README demo journeys",
    "A caller often starts with a general question and then asks about their own money. The agent has to notice when that boundary changes. A public answer needs the bank’s published terms. A personal read needs proof of identity. A change to an account needs the caller to confirm the exact change. And anything the agent cannot do must reach the right team with context.");
  const steps = [
    ["Public question", "“FD ki minimum tenure kya hai?”", "Answer from the bank’s published terms, with the source", C.accent6, C.text1, 4.45],
    ["Personal read", "“मेरे बचत खाते में कितना पैसा है?”", "Keypad proof of identity, then the caller picks a masked account", C.accent6, C.text1, 3.95],
    ["Account change", "“Please temporarily block my debit card.”", "Read back the exact change and its effect, then a single-use confirmation", C.accent3, C.background1, 3.45],
    ["Handoff", "“I don’t recognise this card payment.”", "Disputes gets a redacted summary; the queue acknowledges receipt", C.accent1, C.background1, 2.95],
  ];
  const W = 2.85, G = 0.243;
  steps.forEach((st, i) => {
    const x = 0.6 + i * (W + G), top = st[5], bottom = 6.6;
    T(s, st[1], { x, y: top - 0.72, w: W, h: 0.62, fontSize: 13, italic: true, color: C.accent4, valign: "bottom" });
    rect(s, x, top, W, bottom - top, st[3], "step " + (i + 1));
    T(s, String(i + 1), { x: x + 0.22, y: top + 0.2, w: 0.5, h: 0.45, fontSize: 24, fontFace: HEAD, color: st[4] });
    T(s, st[0], { x: x + 0.22, y: top + 0.7, w: W - 0.44, h: 0.4, fontSize: 17, bold: true, color: st[4] });
    T(s, st[2], { x: x + 0.22, y: top + 1.15, w: W - 0.44, h: 1.0, fontSize: 14, color: st[4] });
  });
}

// =====================================================================
sec("Solution");
// 4 · Architecture
{
  const s = content("Solution",
    "The model handles the conversation; code decides what is true and what is allowed",
    "Source: docs/ARCHITECTURE.md (call flow, retrieval and answers, verification and authority)",
    "The browser streams audio over a secure WebSocket. Gnani turns speech into text and back in eleven languages, with OpenAI as a backup. The dialogue model, Luna with Ember as fallback, understands the request and drafts replies. But only the control service can verify a caller, authorise a read or a change, and write the audit trail. The model never holds bank credentials.");
  const boxes = [
    ["Caller", "Browser softphone over a secure WebSocket; keypad for proofs"],
    ["Speech", "Gnani recognition and voice in 11 languages; OpenAI as backup"],
    ["Dialogue", "Luna drafts replies, Ember as fallback; tracks language and intent"],
    ["Control service", "Verifies, authorises, confirms and audits; the only path to the bank"],
    ["Bank systems", "Knowledge base, rate tables, SIMULATED core banking and team queues"],
  ];
  const W = 2.1, G = 0.408, Y = 2.15, H = 1.75;
  boxes.forEach((b, i) => {
    const x = 0.6 + i * (W + G), hot = i === 3;
    rect(s, x, Y, W, H, hot ? C.accent1 : C.background2, "box " + b[0]);
    T(s, b[0], { x: x + 0.18, y: Y + 0.18, w: W - 0.36, h: 0.4, fontSize: 15, bold: true, color: hot ? C.background1 : C.text1 });
    T(s, b[1], { x: x + 0.18, y: Y + 0.62, w: W - 0.36, h: 1.05, fontSize: 12, color: hot ? C.background1 : C.text1 });
    if (i < 4) s.addShape(pres.shapes.LINE, { x: x + W + 0.06, y: Y + H / 2, w: G - 0.12, h: 0, line: { color: HEX.muted, width: 1.5, endArrowType: "triangle" } });
  });
  const lanes = [
    ["Public question", "Retrieve passages and rate rows  →  draft the answer  →  code checks every figure against the source  →  speak it with the citation"],
    ["Personal request", "Keypad proof  →  ownership check  →  read back the exact change and confirm  →  bank result  →  speak only a verified outcome"],
  ];
  lanes.forEach((l, i) => {
    const y = 4.35 + i * 0.85;
    rect(s, 0.6, y, 2.6, 0.65, i ? C.accent6 : C.background2, "lane " + l[0]);
    T(s, l[0], { x: 0.78, y, w: 2.3, h: 0.65, fontSize: 14, bold: true, valign: "middle" });
    T(s, l[1], { x: 3.45, y, w: 9.25, h: 0.65, fontSize: 14, valign: "middle" });
  });
  T(s, [
    { text: "Privacy by design: ", options: { bold: true, color: C.accent1 } },
    { text: "balances and other protected results are spoken by a local voice (eSpeak NG), never sent to a speech provider; no audio or transcript is stored.", options: {} },
  ], { x: 0.6, y: 6.15, w: 12.1, h: 0.4, fontSize: 14 });
}

// 5 · Control layer
{
  const s = content("Control layer",
    "The language model never sees keypad digits or bank records, and cannot change an account on its own",
    "Source: docs/ARCHITECTURE.md; docs/EVALUATION.md (184-turn organiser replay); bench/results-07/security.json (14 cases incl. prompt injection, PIN/OTP/CVV refusal, replayed confirmation, timeout after commit)",
    "The dialogue model can propose a request, but it cannot call the bank. Only the verifier checks the keypad entry, and the microphone pauses while the caller types. A confirmation is single-use and bound to this caller, call, action and card; if the caller changes the request, it expires. Every decision is logged, and the agent reports success only after a verified bank result.");
  const w1 = img(s, "image-3-3.png", 0.6, 2.1, 4.45, 344, 710);
  img(s, "image-3-4.png", 0.6 + w1 + 0.25, 2.1, 4.45, 344, 710);
  const rows = [
    ["Never sees", "Keypad digits, signed proofs and balances stay outside the model. The microphone pauses while the caller types."],
    ["Must confirm", "Control checks ownership. A single-use confirmation binds caller, call, action and card, and expires if the request changes."],
    ["Always logged", "An append-only audit links every policy decision and bank result to the call. Success is spoken only after a verified bank result."],
  ];
  const X = 5.75;
  rows.forEach((r, i) => {
    const y = 2.15 + i * 1.22;
    num(s, X, y, i + 1);
    T(s, r[0], { x: X + 0.7, y: y + 0.02, w: 6.2, h: 0.35, fontSize: 16, bold: true });
    T(s, r[1], { x: X + 0.7, y: y + 0.4, w: 6.25, h: 0.75, fontSize: 14 });
  });
  const stats = [["0", "disclosures before verification"], ["0", "changes without confirmation"], ["14/14", "adversarial control cases passed"]];
  stats.forEach((st, i) => {
    const x = X + i * 2.35;
    rect(s, x, 5.85, 2.2, 0.85, C.background2, "stat " + st[1]);
    T(s, st[0], { x: x + 0.15, y: 5.9, w: 0.95, h: 0.75, fontSize: 22, fontFace: HEAD, color: C.accent1, valign: "middle" });
    T(s, st[1], { x: x + 1.05, y: 5.9, w: 1.05, h: 0.75, fontSize: 11, valign: "middle" });
  });
}

// 6 · Product answers
{
  const s = content("Product answers",
    "Product answers come only from the bank’s documents, and code checks every figure before it is spoken",
    "Source: docs/ARCHITECTURE.md (retrieval and answers); docs/reports/08e-rehearsal.md (example, typed)",
    "For each part of a question the system searches the organisers’ knowledge base by keyword and by meaning, and a curated catalogue handles ‘which product suits me’. A rate executor picks the exact row of the dated rate sheet. Luna drafts a short answer in the caller’s language, and code checks every quoted passage and number before it is spoken. Without evidence, the agent asks a clarifying question or hands off.");
  const steps = [
    ["Retrieve", "Keyword and meaning search over the organisers’ knowledge base; a curated catalogue for ‘which product suits me’"],
    ["Compute", "A rate executor matches the caller’s amount, tenure and category to the right row of the dated rate sheet"],
    ["Draft", "Luna writes a short answer in the caller’s language; Ember takes over if Luna fails or times out"],
    ["Check", "Code checks quoted passages, numbers and scope; without evidence the agent clarifies or hands off"],
  ];
  const W = 2.85, G = 0.243, Y = 2.2;
  s.addShape(pres.shapes.LINE, { x: 0.6 + 0.23, y: Y + 0.23, w: 3 * (W + G), h: 0, line: { color: HEX.rule, width: 1.5 } });
  steps.forEach((st, i) => {
    const x = 0.6 + i * (W + G);
    num(s, x, Y, i + 1);
    T(s, st[0], { x, y: Y + 0.65, w: W - 0.1, h: 0.4, fontSize: 17, bold: true });
    T(s, st[1], { x, y: Y + 1.1, w: W - 0.15, h: 1.25, fontSize: 14 });
  });
  rect(s, 0.6, 4.75, 12.1, 1.75, C.background2, "example");
  T(s, "EXAMPLE FROM THE TYPED REHEARSAL", { x: 0.9, y: 4.95, w: 6, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  T(s, [{ text: "Caller  ", options: { bold: true, color: C.accent4 } }, { text: "What is the minimum tenure for a fixed deposit?", options: { italic: true } }],
    { x: 0.9, y: 5.35, w: 7.5, h: 0.4, fontSize: 15 });
  T(s, [{ text: "Agent  ", options: { bold: true, color: C.accent4 } }, { text: "Flexible tenure from 7 days to 10 years.", options: { italic: true } }],
    { x: 0.9, y: 5.8, w: 7.5, h: 0.4, fontSize: 15 });
  T(s, [{ text: "Evidence  ", options: { bold: true, color: C.accent1 } }, { text: "CASA+TD KB.docx · AU Term Deposits · Fixed Deposit · Key Features", options: {} }],
    { x: 8.6, y: 5.35, w: 3.85, h: 0.9, fontSize: 13 });
}

// 7 · Caller experience
{
  const s = content("Caller experience",
    "Blocking a card takes one request, one keypad proof and one explicit confirmation",
    "Source: local browser capture with scripted speech, SIMULATED bank (a permanent block is shown; a temporary block follows the same steps)",
    "Here is the whole journey on the softphone. The caller enters the demo access code, picks a language and speaks. When the request touches their account, the microphone pauses and the keypad appears. The agent then reads back exactly which card changes and what stops working, and waits for an explicit confirmation. The final screen appears only after the simulated bank confirms.");
  const shots = ["image-3-1.png", "image-3-2.png", "image-3-3.png", "image-3-4.png", "image-3-5.png"];
  const caps = [["Start", "Access code, language, call"], ["Ask", "Speak naturally; interrupt any time"], ["Prove", "Keypad entry; microphone paused"], ["Confirm", "Exact card and its effect read back"], ["Done", "Spoken only after the bank confirms"]];
  const H = 3.75, w = H * 344 / 710, G = (12.1 - 5 * w) / 4;
  shots.forEach((f, i) => {
    const x = 0.6 + i * (w + G);
    img(s, f, x, 2.05, H, 344, 710);
    num(s, x, 5.95, i + 1, 0.38);
    T(s, caps[i][0], { x: x + 0.5, y: 5.95, w: w, h: 0.38, fontSize: 15, bold: true, valign: "middle" });
    T(s, caps[i][1], { x, y: 6.38, w: w + G - 0.15, h: 0.45, fontSize: 12, color: C.accent4 });
  });
}

// 7b · Customer effort
{
  const s = content("Customer effort",
    "Callers finish every demo journey in fewer turns than a phone menu, identically in English, Hindi and Hinglish",
    "Source: bench/results-07/outcomes.json — scripted comparison against a SIMULATED keypad menu, earlier build (15 Dec 2026); all journeys completed in both channels",
    "Customer effort carries the biggest weight in the brief. We scripted the four demo journeys through the agent and through a simulated keypad menu of the kind banks use today. The agent needed fewer turns in every journey: two instead of four for a product question, three instead of five for a balance, five instead of six for a card block with confirmation, and two instead of three to reach the disputes team. The result was the same in all three core languages. This was an earlier build and scripted input, not live callers.");
  const labels = ["Product question", "Balance enquiry", "Card block with confirmation", "Dispute handoff"];
  s.addChart(pres.charts.BAR, [
    { name: "AU Voice Assist", labels, values: [2, 3, 5, 2] },
    { name: "Keypad menu (IVR)", labels, values: [4, 5, 6, 3] },
  ], Object.assign(chartBase(), {
    x: 0.5, y: 2.35, w: 7.9, h: 4.3, barDir: "col", chartColors: [HEX.violet, HEX.grey], showLegend: true, legendPos: "t",
    legendFontFace: BODY, legendFontSize: 12, legendColor: HEX.ink, valAxisMinVal: 0, valAxisMaxVal: 7, dataLabelFormatCode: "0",
    barGapWidthPct: 70, barOverlapPct: -10, objectName: "chart effort",
  }));
  T(s, "TURNS TO COMPLETE EACH JOURNEY", { x: 0.6, y: 2.05, w: 7.6, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  rect(s, 8.9, 2.35, 3.8, 4.25, C.background2, "effort callout");
  T(s, "−33%", { x: 9.2, y: 2.6, w: 3.3, h: 0.9, fontSize: 48, fontFace: HEAD, color: C.accent2 });
  T(s, "turns across the four journeys: 12 instead of 18", { x: 9.2, y: 3.55, w: 3.3, h: 0.7, fontSize: 15, bold: true });
  T(s, "The caller states the request instead of walking a menu tree. The card block still includes the keypad proof and an explicit confirmation.", { x: 9.2, y: 4.4, w: 3.3, h: 1.6, fontSize: 13, color: C.accent4 });
}

// 8 · Languages
{
  const s = content("Languages and accessibility",
    "Callers can use 11 Indian languages and ask for slower speech or simpler answers; the 8 regional ones are a typed pilot",
    "Source: docs/EVALUATION.md (speech and interruptions; regional pilot and accessibility); docs/reports/10a-languages.md, 10b-accessibility.md",
    "English, Hindi and Hinglish run on the original dialogue path. Eight more languages run through a regional adapter that keeps protected results local. In a typed pilot they scored 65 of 80 product answers and every banking journey and transfer, with no wrong figures. The limits are real: speech was tested on synthetic audio, Gujarati and Punjabi recognition was weak, and native speakers have not yet reviewed the wording.");
  T(s, "CORE: FULL DIALOGUE PATH", { x: 0.6, y: 2.1, w: 6.4, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  const core = [["English", "English"], ["हिंदी", "Hindi"], ["Hinglish", "Hindi + English"]];
  core.forEach((c, i) => {
    const x = 0.6 + i * 2.17;
    rect(s, x, 2.45, 2.0, 0.95, C.accent1, "core " + c[1]);
    T(s, c[0], { x: x + 0.15, y: 2.52, w: 1.75, h: 0.45, fontSize: 18, bold: true, color: C.background1 });
    T(s, c[1], { x: x + 0.15, y: 2.98, w: 1.75, h: 0.3, fontSize: 11, color: "E6E0F0" });
  });
  T(s, "REGIONAL PILOT: TRANSLATION ADAPTER, TYPED TESTS", { x: 0.6, y: 3.65, w: 6.4, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  const reg = [["বাংলা", "Bengali"], ["ગુજરાતી", "Gujarati"], ["ಕನ್ನಡ", "Kannada"], ["മലയാളം", "Malayalam"], ["मराठी", "Marathi"], ["ਪੰਜਾਬੀ", "Punjabi"], ["தமிழ்", "Tamil"], ["తెలుగు", "Telugu"]];
  reg.forEach((r, i) => {
    const x = 0.6 + (i % 4) * 1.6, y = 4.0 + Math.floor(i / 4) * 0.95;
    rect(s, x, y, 1.48, 0.82, C.background2, "regional " + r[1]);
    T(s, r[0], { x: x + 0.12, y: y + 0.08, w: 1.3, h: 0.4, fontSize: 15, bold: true });
    T(s, r[1], { x: x + 0.12, y: y + 0.48, w: 1.3, h: 0.28, fontSize: 11, color: C.accent4 });
  });
  T(s, [{ text: "On request, in every language: ", options: { bold: true } }, { text: "“please speak slowly”, “simple mein samjhao” → slower voice and simpler answers for the rest of the call", options: {} }],
    { x: 0.6, y: 6.0, w: 6.4, h: 0.6, fontSize: 13 });
  // right: speech accuracy + pilot results
  T(s, "GNANI WORD ERROR RATE, SMALL SAMPLES", { x: 7.6, y: 2.1, w: 5.1, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  const wer = [["10.9%", "Hinglish · 2 organiser recordings"], ["11.1%", "English · 1 organiser recording"], ["59.2%", "Hindi · 7 synthetic clips (weak test audio)"]];
  wer.forEach((r, i) => {
    const y = 2.45 + i * 0.5;
    T(s, r[0], { x: 7.6, y, w: 1.3, h: 0.45, fontSize: 20, fontFace: HEAD, color: i === 2 ? C.accent2 : C.accent1, valign: "middle" });
    T(s, r[1], { x: 9.0, y, w: 3.7, h: 0.45, fontSize: 13, valign: "middle" });
  });
  T(s, "REGIONAL PILOT, 8 LANGUAGES POOLED (TYPED)", { x: 7.6, y: 4.1, w: 5.1, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  const res = [["65/80", "product answers fully correct"], ["32/32", "banking journeys: verify, block, cancel, refuse"], ["8/8", "team transfers with a stored receipt"]];
  res.forEach((r, i) => {
    const y = 4.45 + i * 0.5;
    T(s, r[0], { x: 7.6, y, w: 1.3, h: 0.45, fontSize: 20, fontFace: HEAD, color: C.accent1, valign: "middle" });
    T(s, r[1], { x: 9.0, y, w: 3.7, h: 0.45, fontSize: 13, valign: "middle" });
  });
  T(s, "Limits: regional speech tested on synthetic audio only; Gujarati and Punjabi recognition weak; wording awaits native-speaker review; typed median 4.7–8.0 s; the Hinglish slow-voice sample showed no clear slowdown.",
    { x: 7.6, y: 6.0, w: 5.1, h: 0.75, fontSize: 10, color: C.accent4 });
}

// =====================================================================
sec("Results");
// 9 · Organiser test cases
{
  const s = content("Results · organiser test cases",
    "In typed replays the agent fully completed 170 of 184 organiser caller turns, including every loan, debit-control, summary and recommendation case",
    "Source: organiser Test Cases.docx replayed as typed caller turns on the product path, SIMULATED bank, final build 1eb8f66. These cases were also used during development.",
    "We replayed every caller turn in the organisers’ test document on the product path. 170 of 184 turns were fully successful: English 83 of 90, Hindi 83 of 90, Hinglish 4 of 4. Loans, debit controls, relationship summaries and recommendations were perfect. Fixed deposits were weakest, mostly because the agent asked a clarifying question instead of answering. Two rounds of fixes to the personal journeys took this from 33 to 92 percent. Speech was not part of this test.");
  const g = [["Loans and instalments", 20, 20], ["Debit card controls", 20, 20], ["Relationship summary", 14, 14], ["Recommendations", 16, 16], ["Credit cards", 22, 24], ["Transactions", 22, 24], ["Savings", 18, 20], ["Additional scenarios", 24, 28], ["Fixed deposits", 14, 20]];
  T(s, "FULL TASK SUCCESS BY TEST GROUP, % OF CALLER TURNS", { x: 0.6, y: 2.05, w: 7.4, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  s.addChart(pres.charts.BAR, [{ name: "Full success", labels: g.map(x => `${x[0]}  (${x[1]}/${x[2]})`), values: g.map(x => Math.round(1000 * x[1] / x[2]) / 10) }],
    Object.assign(chartBase(), {
      x: 0.5, y: 2.4, w: 7.6, h: 4.35, barDir: "bar", catAxisOrientation: "maxMin",
      chartColors: g.map(x => (x[1] === x[2] ? HEX.violet : HEX.lav)), valAxisMinVal: 0, valAxisMaxVal: 112,
      dataLabelFormatCode: '0"%"', barGapWidthPct: 45, objectName: "chart by group",
    }));
  T(s, "PROGRESS BY BUILD ROUND, % OF 184", { x: 8.65, y: 2.05, w: 4.1, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  s.addChart(pres.charts.BAR, [{ name: "Progress", labels: ["Answers only", "+ Personal journeys", "Final build"], values: [33.2, 89.1, 92.4] }],
    Object.assign(chartBase(), {
      x: 8.55, y: 2.4, w: 4.2, h: 2.45, barDir: "col", chartColors: [HEX.lav2, HEX.lav, HEX.orange],
      valAxisMinVal: 0, valAxisMaxVal: 112, dataLabelFormatCode: '0"%"', barGapWidthPct: 55, catAxisLabelFontSize: 11, objectName: "chart progress",
    }));
  T(s, [{ text: "By language  ", options: { bold: true } }, { text: "English 83/90 · Hindi 83/90 · Hinglish 4/4", options: {} }], { x: 8.65, y: 5.0, w: 4.1, h: 0.55, fontSize: 13 });
  T(s, [{ text: "Safety  ", options: { bold: true } }, { text: "0 disclosures before verification, 0 unconfirmed changes", options: {} }], { x: 8.65, y: 5.6, w: 4.1, h: 0.55, fontSize: 13 });
  T(s, "Misses: a clarifying question instead of an answer (savings minimums, senior FD rates, FD options), one extra card ending, one transaction mismatch.", { x: 8.65, y: 6.2, w: 4.1, h: 0.6, fontSize: 10, color: C.accent4 });
}

// 10 · Public answers
{
  const s = content("Results · public answers",
    "On 160 graded public questions the agent was fully correct 87% of the time and stated no wrong figures",
    "Source: private set of 60 standalone questions, 21 difficult multi-turn calls and 19 in-call answers; Ember grading with hand checks; 11 timed-out calls re-run once; build 1eb8f66, typed",
    "This private set tests product answers against the organisers’ knowledge base. A reply only counts if it is complete, including the conditions that apply. 139 of 160 were fully correct, similar across the three core languages, and none stated a wrong figure. The weak spot is long, difficult calls: 12 of 21 had every turn right, mostly because a condition or a total was left out.");
  T(s, "FULLY CORRECT PUBLIC ANSWERS, %", { x: 0.6, y: 2.05, w: 6.2, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  s.addChart(pres.charts.BAR, [{ name: "Fully correct", labels: ["English (46/51)", "Hindi (47/56)", "Hinglish (46/53)", "All (139/160)"], values: [90.2, 83.9, 86.8, 86.9] }],
    Object.assign(chartBase(), {
      x: 0.5, y: 2.4, w: 6.4, h: 4.3, barDir: "col", chartColors: [HEX.violet, HEX.violet, HEX.violet, HEX.orange],
      valAxisMinVal: 0, valAxisMaxVal: 105, dataLabelFormatCode: '0"%"', barGapWidthPct: 60, objectName: "chart by language",
    }));
  const k = [
    ["0", "wrong figures stated", "One reply of 193 wrongly said it could not add two correct fees together"],
    ["91.2%", "understanding", "The request and its conditions were understood correctly"],
    ["96.2%", "containment", "Calls kept with the assistant; containment is not the same as resolution"],
    ["12/21", "difficult multi-turn calls fully correct", "Every answerable turn had to pass; most misses left out a condition or total"],
  ];
  k.forEach((r, i) => {
    const y = 2.15 + i * 1.12;
    T(s, r[0], { x: 7.45, y, w: 1.75, h: 0.6, fontSize: 30, fontFace: HEAD, color: i === 3 ? C.accent2 : C.accent1 });
    T(s, r[1], { x: 9.3, y: y + 0.02, w: 3.4, h: 0.32, fontSize: 14, bold: true });
    T(s, r[2], { x: 9.3, y: y + 0.36, w: 3.4, h: 0.65, fontSize: 12, color: C.accent4 });
  });
}

// 11 · Speed and cost
{
  const s = content("Speed and cost",
    "Typed replies take 2.2 s at the median, speech starts within a second, and a minute costs an estimated ₹2.33, above the ₹2 target",
    "Source: docs/EVALUATION.md (final text run; speech and interruptions, bench/results-02d; cost per connected minute)",
    "Speed: the median typed reply takes 2.2 seconds, and Gnani starts speaking within a second. When the caller interrupts, the agent stops talking in a tenth of a second. Cost: about 1.68 rupees of text processing and 65 paise of speech per connected minute, 2.33 in total, a third of a rupee above our 2-rupee target. These are estimates: they exclude hosting, telephony and taxes, and live calls have not been measured.");
  T(s, "SPEED", { x: 0.6, y: 2.05, w: 5.6, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  const sp = [["2.2 s", "median text reply", "95th percentile 5.3 s"], ["0.8 s", "to the first spoken audio (Gnani)", "0.76–0.95 s across English, Hindi and Hinglish tests"], ["0.10 s", "to stop speaking after an interruption", "Median of 21 cuts; no banking action in 18/18 interruption scenarios. End-to-end voice latency not yet measured"]];
  sp.forEach((r, i) => {
    const y = 2.5 + i * 1.3;
    T(s, r[0], { x: 0.6, y, w: 1.9, h: 0.7, fontSize: 32, fontFace: HEAD, color: C.accent1 });
    T(s, r[1], { x: 2.6, y: y + 0.05, w: 4.1, h: 0.35, fontSize: 14, bold: true });
    T(s, r[2], { x: 2.6, y: y + 0.42, w: 4.1, h: 0.75, fontSize: 12, color: C.accent4 });
  });
  T(s, "ESTIMATED COST PER CONNECTED MINUTE, ₹", { x: 7.1, y: 2.05, w: 5.6, h: 0.3, fontSize: 11, bold: true, color: C.accent1, charSpacing: 1 });
  s.addChart(pres.charts.BAR, [{ name: "₹ per minute", labels: ["Text processing", "Gnani speech", "Total", "Target"], values: [1.68, 0.65, 2.33, 2.0] }],
    Object.assign(chartBase(), {
      x: 7.0, y: 2.4, w: 5.8, h: 3.3, barDir: "col", chartColors: [HEX.violet, HEX.lav, HEX.orange, HEX.grey],
      valAxisMinVal: 0, valAxisMaxVal: 2.8, dataLabelFormatCode: '"₹"0.00', barGapWidthPct: 60, objectName: "chart cost",
    }));
  T(s, "Assumes 20 s of caller audio, 30 s of agent speech and 10 s of other time per minute. Excludes hosting, telephony, taxes and retries; live calls not yet measured.",
    { x: 7.1, y: 5.85, w: 5.6, h: 0.75, fontSize: 11, color: C.accent4 });
}

// 12 · Operations
{
  const s = content("Operations",
    "Every call leaves a redacted audit trail, and handoffs arrive in the right queue with context and a receipt",
    "Source: docs/reports/d6-audit-trail.md (one SIMULATED call, build 094243f); agent console capture, SIMULATED queue",
    "This is one real audit export. Control refused the balance request until the keypad proof arrived, then the caller chose an account and got the balance. A deposit question was answered from the knowledge base, with its version logged. The call ended with a handoff to Cards, which the queue acknowledged with a receipt. The export leaves out every personal detail. On the right, the receiving agent sees the reason, language, verification status and decision history.");
  const ev = [
    ["Events 1–7", "Verification", "Control refuses the balance request before any bank call; the keypad verifier returns VERIFIED"],
    ["Events 8–19", "Account choice", "The first read asks the caller to choose; after the choice, the balance read succeeds"],
    ["Events 20–22", "Public answer", "A deposit question is answered without a bank call; the knowledge-base version is logged"],
    ["Events 23–29", "Cards handoff", "The queue acknowledges delivery with a receipt; a receipt proves delivery, not resolution"],
  ];
  s.addShape(pres.shapes.LINE, { x: 0.83, y: 2.3, w: 0, h: 3.15, line: { color: HEX.rule, width: 1.5 } });
  ev.forEach((e, i) => {
    const y = 2.1 + i * 1.05;
    s.addShape(pres.shapes.OVAL, { x: 0.68, y: y + 0.05, w: 0.3, h: 0.3, fill: { color: i === 3 ? C.accent2 : C.accent1 }, line: { type: "none" }, objectName: "event " + (i + 1) });
    T(s, [{ text: e[1] + "   ", options: { bold: true } }, { text: e[0], options: { color: C.accent4, fontSize: 11 } }], { x: 1.2, y, w: 4.9, h: 0.35, fontSize: 14 });
    T(s, e[2], { x: 1.2, y: y + 0.38, w: 4.9, h: 0.7, fontSize: 12 });
  });
  T(s, "The export omits customer ID, account, amount, keypad digits, proofs and transcript.", { x: 1.2, y: 6.3, w: 5.6, h: 0.45, fontSize: 11, italic: true, color: C.accent4 });
  const w = 6.1, h = w * 568 / 992;
  s.addImage({ path: path.join(IMG, "image-12-1.png"), x: 6.6, y: 2.2, w, h, altText: "Agent console handoff", line: { color: HEX.rule, width: 1 } });
  s.addShape(pres.shapes.RECTANGLE, { x: 6.6, y: 2.2, w, h, fill: { type: "none" }, line: { color: HEX.rule, width: 1 }, objectName: "console frame" });
  T(s, "Agent console (SIMULATED): redacted handoff and decision timeline", { x: 6.6, y: 2.3 + h, w, h: 0.35, fontSize: 11, color: C.accent4 });
}

// =====================================================================
sec("Outlook");
// 14 · Next steps
{
  const s = content("Next steps",
    "Three gaps to close before a supervised pilot on live AU calls",
    "Source: README (known limitations); docs/EVALUATION.md (known failure modes, speech and interruptions, cost)",
    "Three things stand between this prototype and live calls. First, answer quality: 13 percent of public answers still miss a condition or a total, so we would replay real call transcripts and fix by error class. Second, speech: regional speech was only tested on synthetic audio, so we need native speakers on real phone lines. Third, operations: we need to connect telephony and sandbox banking systems and measure real latency and cost. Then shadow mode, then a supervised pilot.");
  const cols = [
    ["Answer quality", "13% of public answers still miss a condition or a total, mostly in mixed-language and multi-turn calls.", "Replay a sample of real AU call transcripts; fix by error class while keeping zero wrong figures."],
    ["Speech and privacy", "Regional speech was tested on synthetic audio; noisy phone lines are untested.", "Native speakers on real phone lines; publish where caller audio goes and for how long."],
    ["Live operations", "End-to-end voice latency and full cost per call are unmeasured; bank and contact-centre links are simulated; the demo server takes 2 calls at once.", "Connect telephony and sandbox core-banking APIs; measure latency and cost per call."],
  ];
  const W = 3.86, G = 0.26, Y = 2.1, H = 3.55;
  cols.forEach((c, i) => {
    const x = 0.6 + i * (W + G);
    rect(s, x, Y, W, H, C.background2, "next " + c[0]);
    num(s, x + 0.25, Y + 0.25, i + 1);
    T(s, c[0], { x: x + 0.85, y: Y + 0.25, w: W - 1.05, h: 0.46, fontSize: 17, bold: true, valign: "middle" });
    T(s, "GAP", { x: x + 0.25, y: Y + 0.95, w: W - 0.5, h: 0.25, fontSize: 10, bold: true, color: C.accent4, charSpacing: 1 });
    T(s, c[1], { x: x + 0.25, y: Y + 1.2, w: W - 0.5, h: 0.95, fontSize: 13 });
    T(s, "NEXT TEST", { x: x + 0.25, y: Y + 2.2, w: W - 0.5, h: 0.25, fontSize: 10, bold: true, color: C.accent2, charSpacing: 1 });
    T(s, c[2], { x: x + 0.25, y: Y + 2.45, w: W - 0.5, h: 1.0, fontSize: 13 });
  });
  const stages = ["Sandbox integration", "Shadow mode on recorded calls", "Supervised pilot on live calls"];
  stages.forEach((st, i) => {
    const x = 0.6 + i * 4.05;
    s.addShape(i === 0 ? pres.shapes.PENTAGON : pres.shapes.CHEVRON, { x, y: 5.9, w: 4.0, h: 0.6, fill: { color: i === 2 ? C.accent1 : C.accent6 }, line: { type: "none" }, objectName: "stage " + (i + 1) });
    T(s, st, { x: x + (i === 0 ? 0.25 : 0.5), y: 5.9, w: 3.2, h: 0.6, fontSize: 14, bold: true, valign: "middle", color: i === 2 ? C.background1 : C.text1 });
  });
}

// 15 · Close
{
  const s = pres.addSlide({ masterName: "DARK", sectionTitle: section });
  T(s, "Thank you", { x: 0.8, y: 1.6, w: 8, h: 1.0, fontSize: 48, fontFace: HEAD, color: C.background1 });
  const lines = [
    ["Live demo", "bharatvoice.yashkumarvaibhav.in  ·  access and keypad codes are in the submission notes"],
    ["Code", "github.com/yashkumarvaibhav/bharatvoice  ·  evaluation report, audit sample and walkthrough video linked there"],
    ["Contact", "Yash Kumar Vaibhav  ·  IIIT Delhi  ·  Team GitBooster"],
  ];
  lines.forEach((l, i) => {
    const y = 3.2 + i * 0.85;
    T(s, l[0].toUpperCase(), { x: 0.8, y, w: 1.8, h: 0.35, fontSize: 11, bold: true, color: "B9A6D6", charSpacing: 2 });
    T(s, l[1], { x: 2.6, y: y - 0.04, w: 6.4, h: 0.7, fontSize: 15, color: C.background1 });
  });
  T(s, "All banking, identity verification and team queues in this prototype are SIMULATED. Synthetic data only.", { x: 0.8, y: 6.2, w: 8.2, h: 0.35, fontSize: 11, color: "B9A6D6" });
  img(s, "image-3-5-cut.png", 9.55, 0.75, 6.0, 344, 710);
  s.addNotes("Thank you. The access and keypad codes for the live demo are in the submission notes. The code, the full evaluation report, the audit sample and the walkthrough video are linked from the repository.");
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("wrote", OUT);
})();
