import { judge, makeChecker } from "./checker.js";
import { parseAnswer } from "./parse.js";

const $ = (id) => document.getElementById(id);
const SAYS = {
  scam: ["This looks like a scam", "Do not reply, click, call or pay. Block the sender and delete the message."],
  suspicious: ["Be careful with this one", "It has some signs of a scam. Check with the company or the person yourself, on a number or app you already trust."],
  spam: ["This looks like advertising", "Probably a real promotion, not a trick to steal from you. If you want the offer, open the company's own app."],
  safe: ["No signs of a scam", "It reads like an ordinary message. Still, never share an OTP or PIN, and never pay someone you cannot check."],
  short: ["That is too short to judge", "Paste the whole message, with any link or phone number in it."],
};
const KAVACH = { scam: "a scam", suspicious: "suspicious", spam: "just advertising", safe: "safe" };
const COMMON = new Set("a an and are as at be by call can customer dear do for from has have hi i if in is it me my no not of ok on or our please sir so that the this to us was we will with you your and am aap aapka aapke hai ho ka ke ki ko main me mein par se indha unga ungal இந்த உங்கள் ஒரு आपका आपके है हो का के की को में से पर".split(" "));

const examples = (await (await fetch("examples.json")).json()).map((e) => ({ ...e, ...parseAnswer(e.raw) }));
const ORDER = [0, 9, 3, 8, 1, 5, 11, 4];
let loading = null;
const checker = () => loading ??= fetch("checker.json").then((r) => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(makeChecker).catch((e) => { loading = null; throw e; });

function drawBubble(message, words) {
  const loud = new Set(words.filter((w) => !COMMON.has(w)));
  $("bubble").replaceChildren(...message.split(/(\p{L}[\p{L}\u0900-\u0dff]*)/gu).map((part, i) => {
    if (i % 2 === 0 || !loud.has(part.toLowerCase())) return part;
    const mark = document.createElement("mark"); mark.textContent = part; return mark;
  }));
}

async function check(example = null) {
  const message = $("message").value.trim();
  if (!message) { $("message").focus(); $("hint").textContent = "Type or paste a message first."; return; }
  $("go").disabled = true; $("go").textContent = "Reading it…";
  try {
    const result = judge(message, await checker());
    const verdict = result.known < 8 || message.length < 12 ? "short" : result.verdict;
    $("verdict").textContent = SAYS[verdict][0];
    $("advice").textContent = SAYS[verdict][1];
    const signs = verdict === "short" ? [] : result.signs.slice(0, 4);
    $("signs").replaceChildren(...signs.map((s) => { const li = document.createElement("li"); li.textContent = s; return li; }));
    $("why").hidden = !signs.length;
    $("big").hidden = !example?.verdict;
    if (example?.verdict) $("big").textContent = `The full Kavach model, with 2 billion parameters, called this one ${KAVACH[example.verdict]}. That answer was recorded.`;
    drawBubble(message, verdict === "short" ? [] : result.words);
    document.body.dataset.verdict = verdict === "short" ? "waiting" : verdict;
    $("form").hidden = true; $("result").hidden = false;
    $("answer").focus({ preventScroll: true });
    $("title").scrollIntoView({ block: "nearest" });
  } catch {
    $("hint").textContent = "The checker did not load. Check your internet connection and press the button again.";
  }
  $("go").disabled = false; $("go").textContent = "Check this message";
}

function edit(clear) {
  if (clear) $("message").value = "";
  document.body.dataset.verdict = "waiting";
  $("form").hidden = false; $("result").hidden = true; $("hint").textContent = HINT;
  for (const b of $("list").querySelectorAll("button")) b.removeAttribute("aria-current");
  $("message").focus();
}

const HINT = $("hint").textContent;
$("form").onsubmit = (event) => { event.preventDefault(); check(); };
$("message").onkeydown = (event) => { if (event.key === "Enter" && !event.shiftKey && !event.isComposing && matchMedia("(pointer: fine)").matches) { event.preventDefault(); check(); } };
$("message").onfocus = () => checker().catch(() => {});
$("again").onclick = () => edit(true);
$("change").onclick = () => edit(false);
$("list").append(...ORDER.map((i) => {
  const li = document.createElement("li"), b = document.createElement("button");
  b.type = "button"; b.textContent = examples[i].message; b.title = examples[i].message;
  b.onclick = () => {
    for (const other of $("list").querySelectorAll("button")) other.removeAttribute("aria-current");
    b.setAttribute("aria-current", "true"); $("message").value = examples[i].message; check(examples[i]);
  };
  li.append(b); return li;
}));
