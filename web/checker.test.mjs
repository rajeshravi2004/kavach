// node web/checker.test.mjs: the page's sums must match the Python that trained the checker.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { judge, makeChecker } from "./site/checker.js";

const read = (name) => JSON.parse(readFileSync(new URL(name, import.meta.url), "utf8"));
const check = makeChecker(read("./site/checker.json")), tries = read("./tries.json"), expected = read("./tries.expected.json");
let right = 0;
tries.forEach(({ message, truth }, i) => {
  const r = judge(message, check);
  assert.ok(Math.abs(r.scam - expected[i]) < 0.04, `${r.scam} is not ${expected[i]}: ${message}`);
  const explained = ["scam", "suspicious", "unsure"].includes(r.verdict);
  assert.equal(r.signs.length > 0, explained, `a warning needs a reason, and only a warning: ${message}`);
  const warned = r.verdict === "scam" || r.verdict === "suspicious";
  if (warned === (truth === "scam")) right++; else console.log("wrong:", r.verdict, message);
  if (process.argv.includes("-v")) console.log(r.verdict, r.signs.length, r.words.join(" "), "|", message.slice(0, 60));
});
// Nobody can tell from these words who is asking, so the page must say so, and say why.
for (const message of ["please brother, send me 1000 now", "send money", "Can you lend me 2000 till salary day?", "Bhai 2000 bhej do jaldi, kal de dunga", "Machan 1000 anuppu da urgent", "भाई पैसे भेज दो", "பணம் அனுப்பு"]) {
  const r = judge(message, check);
  assert.equal(r.verdict, "unsure", message);
  assert.ok(r.asksMoney && r.signs.length, message);
}
// Mentioning money is not asking for it.
for (const message of ["Anna, Rs 500 gpay panniten, paathutu sollunga.", "Maine 500 bhej diye hain, check kar lo", "Rs 500 sent to RAVI K. Ref 530912345678", "Never send money to anyone you do not know."]) assert.ok(!judge(message, check).asksMoney, message);
// A strong sign still wins over "not sure".
assert.equal(judge("Hi mom this is my new number, my phone broke. Please send 15000 now", check).verdict, "scam");
assert.ok(right >= 27, `only ${right} of ${tries.length} right`);
console.log(`${right} of ${tries.length} everyday messages judged correctly`);
