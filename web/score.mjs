// node web/score.mjs [val_real|test_real|synthetic_test] [-v]: what the page would say about messages it has never seen.
import { readFileSync } from "node:fs";
import { judge, makeChecker } from "./site/checker.js";

const check = makeChecker(JSON.parse(readFileSync(new URL("./site/checker.json", import.meta.url), "utf8")));
const names = process.argv.slice(2).filter((a) => !a.startsWith("-"));
for (const name of names.length ? names : ["val_real", "test_real", "synthetic_test"]) {
  const says = {}, bare = [];
  for (const line of readFileSync(new URL(`../data/${name}.jsonl`, import.meta.url), "utf8").split("\n").filter(Boolean)) {
    const row = JSON.parse(line), message = row.prompt.split("\nMessage: ").slice(1).join("\nMessage: ");
    let truth = JSON.parse(row.completion).verdict;
    if (truth === "suspicious") truth = "scam";
    const r = judge(message, check);
    ((says[truth] ??= {})[r.verdict] ??= 0); says[truth][r.verdict]++;
    if ((r.verdict === "scam" || r.verdict === "suspicious") && !r.signs.length) bare.push([truth, r.scam.toFixed(2), message.slice(0, 170)]);
    if (process.argv.includes("-u") && r.verdict === "unsure") console.log(truth, r.scam.toFixed(2), message.slice(0, 170));
  }
  console.log(name);
  for (const [truth, counts] of Object.entries(says)) {
    const all = Object.values(counts).reduce((a, b) => a + b), part = (...v) => `${(100 * v.reduce((s, k) => s + (counts[k] ?? 0), 0) / all).toFixed(1)}%`;
    console.log(`  truly ${truth} (${all}): warned ${part("scam", "suspicious")}, not sure ${part("unsure")}`, JSON.stringify(counts));
  }
  console.log(`  warned without a reason: ${bare.length}`);
  if (process.argv.includes("-v")) for (const b of bare.slice(0, 45)) console.log("   ", b.join(" | "));
}
