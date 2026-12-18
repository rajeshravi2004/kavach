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
  const warned = r.verdict === "scam" || r.verdict === "suspicious";
  if (warned === (truth === "scam")) right++; else console.log("wrong:", r.verdict, message);
  if (process.argv.includes("-v")) console.log(r.verdict, r.signs.length, r.words.join(" "), "|", message.slice(0, 60));
});
assert.ok(right >= 27, `only ${right} of ${tries.length} right`);
console.log(`${right} of ${tries.length} everyday messages judged correctly`);
