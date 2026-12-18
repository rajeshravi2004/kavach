import { findFlags, parseAnswer } from "./parse.js";

const $ = (id) => document.getElementById(id);
const VERDICTS = { scam: "Scam", suspicious: "Suspicious", spam: "Just advertising", safe: "Safe" };
// For readers who do not know the language; written for this page, not by the model.
const ENGLISH = {
  Hinglish0: "Your electricity will be cut at 9:30 tonight because last month's bill was not updated. Call the electricity officer at once.",
  Tanglish0: "Earn 3,000 to 8,000 a day from home! Just watch YouTube videos. Registration fee only 499. Join now through this link.",
  Hindi0: "Congratulations! Your number was chosen in the KBC lucky draw. You have won 25 lakh rupees. Pay 8,500 rupees tax into this account to receive it.",
  Tamil0: "Your bank account has been blocked. To reactivate it, enter your OTP at this link at once.",
  Hinglish1: "Hi Mummy, my phone is broken, this is my new number. I need 15,000 urgently, send it to this UPI, I'll return it by evening.",
  Tanglish1: "Ma, I'm on the bus, I'll be home by 7. Shall I buy milk on the way?",
};

const seen = {};
const examples = (await (await fetch("examples.json")).json()).map((e) => {
  seen[e.language] = (seen[e.language] ?? -1) + 1;
  return { ...e, ...parseAnswer(e.raw), english: ENGLISH[e.language + seen[e.language]], guess: null };
});
// Mix scams and genuine messages, so the order gives nothing away.
const ORDER = [0, 9, 3, 1, 8, 5, 11, 4, 7, 6, 10, 2];
const messages = ORDER.map((i) => examples[i]);
let current = 0;

const danger = (verdict) => verdict === "scam" || verdict === "suspicious";
const modelRight = (m) => danger(m.verdict) === danger(m.truth);
const guessRight = (m) => (m.guess === "scam") === danger(m.truth);

function drawList() {
  $("list").replaceChildren(...messages.map((m, i) => {
    const li = document.createElement("li"), b = document.createElement("button"), snip = document.createElement("span"), mark = document.createElement("span");
    b.type = "button"; snip.className = "snip"; mark.className = "mark";
    snip.textContent = `${m.sender}: ${m.message}`;
    mark.textContent = m.guess ? VERDICTS[m.verdict] : "";
    if (i === current) b.setAttribute("aria-current", "true");
    b.onclick = () => show(i);
    b.append(snip, mark); li.append(b); return li;
  }));
}

function drawMessage(m) {
  const spans = m.guess ? findFlags(m.message, m.flags) : [];
  const parts = []; let at = 0;
  for (const [start, end] of spans) {
    const mark = document.createElement("mark"); mark.textContent = m.message.slice(start, end);
    parts.push(m.message.slice(at, start), mark); at = end;
  }
  $("bubble").replaceChildren(...parts, m.message.slice(at));
}

function show(i) {
  current = i;
  const m = messages[i];
  $("sender").textContent = m.sender;
  $("channel").textContent = `${m.channel}, in ${m.language}`;
  $("english").hidden = !m.english;
  $("english").textContent = m.english ? `In English: ${m.english}` : "";
  $("ask").hidden = Boolean(m.guess); $("answer").hidden = !m.guess;
  document.body.dataset.verdict = m.guess ? m.verdict : "waiting";
  drawMessage(m); drawList();
  if (m.guess) {
    $("verdict").textContent = VERDICTS[m.verdict];
    $("advice").textContent = m.advice ?? "";
    $("flags").textContent = m.flags.length ? `Warning signs it listed: ${m.flags.join(", ")}.` : "";
    const really = { scam: "a scam", safe: "genuine", spam: "a genuine advertisement" }[m.truth];
    const outcome = modelRight(m)
      ? guessRight(m) ? "You and Kavach were both right." : "Kavach was right; you were not."
      : guessRight(m) ? "You were right; Kavach was wrong." : "You and Kavach were both wrong.";
    $("truth").textContent = `This message is ${really}. ${outcome}${m.repeated ? " (Kavach also repeated itself over and over; only its first answer is shown.)" : ""}`;
  }
  const done = messages.filter((x) => x.guess);
  $("next").textContent = done.length === messages.length ? "Start again" : "Next message";
  $("tally").textContent = done.length ? `So far, out of ${done.length}: you ${done.filter(guessRight).length}, Kavach ${done.filter(modelRight).length}.` : "";
}

for (const b of document.querySelectorAll("[data-guess]")) b.onclick = () => { messages[current].guess = b.dataset.guess; show(current); $("answer").focus({ preventScroll: true }); };
$("next").onclick = () => {
  if (messages.every((m) => m.guess)) messages.forEach((m) => { m.guess = null; });
  for (let k = 1; k <= messages.length; k++) { const i = (current + k) % messages.length; if (!messages[i].guess) { show(i); break; } }
  $("title").scrollIntoView({ block: "nearest" });
};
show(0);
