// The model answers in JSON, but sometimes leaves out the last "}" or repeats itself inside "advice".
// Reads the first complete value of each field instead of failing.
export function parseAnswer(raw) {
  const text = (name) => new RegExp(`"${name}":"([^"]*)"`).exec(raw)?.[1] ?? null;
  const flags = /"red_flags":\[(.*?)\]/s.exec(raw)?.[1] ?? "";
  const advice = text("advice");
  const repeated = Boolean(advice?.startsWith("{"));
  return { verdict: text("verdict"), flags: [...flags.matchAll(/"([^"]*)"/g)].map((m) => m[1]), advice: repeated ? null : advice, repeated };
}

/** Where the flags appear in the message, as sorted, non-overlapping [start, end] pairs. */
export function findFlags(message, flags) {
  const spans = [], lower = message.toLowerCase();
  for (const flag of flags) {
    let at = lower.indexOf(flag.toLowerCase()), length = flag.length;
    if (at < 0 && /link|domain/i.test(flag)) { const url = /https?:\/\/\S+/.exec(message); if (url) [at, length] = [url.index, url[0].length]; }
    if (at >= 0) spans.push([at, at + length]);
  }
  return spans.sort((a, b) => a[0] - b[0]).filter(([start], i, all) => !all.slice(0, i).some(([, end]) => end > start));
}
