// Reads a message inside the page. The same sums as web/train_checker.py; nothing is sent anywhere.
const URL_ = /<url>|https?\s*:?\s*\/*\s*\S*|www\.\S+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|in|org|net|info|xyz|top|co|ly|me|site|online|link|shop|club|app|io|cc|live|gd|id)\b(?:\/\S*)?/gi;
const PHONE = /<phone_number>|\+?\d[\d\s-]{8,}\d/gi;
const NUMBER = /<[a-z_]+>|[\d०-९௦-௯][\d०-९௦-௯,.]*/gi;
const WORD = /\p{L}[\p{L}\u0900-\u0dff]*/gu;
const STAND_INS = new Set(["zurl", "zphone", "znum"]);

export const words = (message) => message.toLowerCase().replace(URL_, " zurl ").replace(PHONE, " zphone ").replace(NUMBER, " znum ").match(WORD) ?? [];

// [feature, the word it came from]
function* features(ws) {
  for (const w of ws) yield ["w:" + w, w];
  for (let i = 1; i < ws.length; i++) yield [`b:${ws[i - 1]} ${ws[i]}`, null];
  for (const w of ws) {
    if (STAND_INS.has(w)) continue;
    const padded = [...` ${w} `];
    for (const n of [3, 4, 5]) for (let i = 0; i + n <= padded.length; i++) yield ["c:" + padded.slice(i, i + n).join(""), w];
  }
}

export function makeChecker(model) {
  const index = new Map(model.features.map((f, i) => [f, i]));
  return (message) => {
    const counts = new Map(), from = new Map();
    for (const [f, w] of features(words(message))) {
      if (!index.has(f)) continue;
      counts.set(f, (counts.get(f) ?? 0) + 1);
      if (w) from.set(f, (from.get(f) ?? new Set()).add(w));
    }
    let norm = 0;
    for (const [f, n] of counts) norm += ((1 + Math.log(n)) * model.idf[index.get(f)]) ** 2;
    norm = Math.sqrt(norm) || 1;
    const sums = [...model.bias], pull = {};
    for (const [f, n] of counts) {
      const row = model.weights[index.get(f)], x = (1 + Math.log(n)) / norm / model.scale;
      row.forEach((w, c) => { sums[c] += w * x; });
      for (const w of from.get(f) ?? []) pull[w] = (pull[w] ?? 0) + (row[0] - row[2]) * x;
    }
    const top = Math.max(...sums), e = sums.map((s) => Math.exp(s - top)), all = e.reduce((a, b) => a + b);
    const [scam, spam, safe] = e.map((v) => v / all);
    return { scam, spam, safe, known: counts.size, pull };
  };
}

// Warning signs a person can check for themselves. The strong ones are never called safe.
const SIGNS = [
  [/\b(digital(ly)? arrest|arrest warrant)\b|डिजिटल अरेस्ट|டிஜிட்டல் (அரெஸ்ட்|கைது)/i, "It talks about an arrest. Police never arrest anyone over a call, and “digital arrest” does not exist.", true],
  [/\b(enter|type|put|use|share|daal\w*|dal\w*)\b.{0,25}\b(upi|mpin|atm)?\s*pin\b.{0,50}\b(receive|get|accept|claim|money|cashback|refund)/i, "It asks for your PIN so that you can receive money. You never need a PIN to receive money.", true],
  [/(?<!not |never |n't )\b(share|send|tell|forward|give)\b(?! (it|this|the code|your otp|otp) (with|to) (any|no))[^.!]{0,30}\b(otp|code|cvv|password)\b|\bOTP (batao|bata|bhejo|sollunga|anuppunga)\b|OTP (உள்ளிடவும்|சொல்லுங்கள்|அனுப்பவும்)|ओटीपी (बताएं|बताइए|भेजें)/i, "It asks for a code. Anyone who has your code can get into your account.", true],
  [/\b(guarantee\w*|assured|sure.?shot)\b.{0,30}\b(profit|return|income)|\b\d{2,}\s?% (profit|return)|double your money/i, "It promises a sure profit. No real investment can.", true],
  [/\b(processing|registration|file|joining|service|release)\s?(fee|charge|tax)|प्रोसेसिंग फीस|रजिस्ट्रेशन फीस|फाइल चार्ज|பதிவு கட்டணம்/i, "It wants a fee first. Prizes, loans and jobs that ask you to pay first are not real.", true],
  [/\b(won|winner|lottery|lucky draw|prize)\b|लॉटरी|लकी ड्रॉ|जीत|லாட்டரி|பரிசு/i, "It says you won something.", false],
  [/\b(block\w*|suspend\w*|disconnect\w*|deactivat\w*|freez\w*|frozen|expire[ds]?|band ho|kat jayeg\w*)\b|बंद हो|काट दी|முடக்க|துண்டிக்க/i, "It threatens to cut off or block something.", false],
  [/\b(urgent\w*|immediately|within \d+ (hour|hr|min)\w*|tonight|turant|last chance|udane?)\b|तुरंत|உடனே|உடனடி/i, "It rushes you.", false],
  [/\bkyc\b|केवाईसी/i, "It mentions KYC. Banks do not update KYC through a link in a message.", false],
  [/\b(new number|phone (is )?(broke\w*|lost|damaged))\b/i, "It claims to be someone you know on a new number. Call their old number to check.", false],
  [/\b(bit\.ly|tinyurl|cutt\.ly|t\.ly|rb\.gy|is\.gd|shorturl)\b|https?:\/\/\S*\.(xyz|top|online|site|club|live|shop|info)\b|\b[a-z]+-[a-z-]+\.(in|com|xyz|top|online|site|info)\b/i, "The link hides or imitates a real website's name.", false],
  [/\bwork from home\b|\bpart.?time job\b|\bearn\b.{0,30}\b(daily|per day|a day)\b/i, "It offers easy money for little work.", false],
];

export function judge(message, check) {
  const p = check(message);
  const signs = SIGNS.filter(([pattern]) => pattern.test(message));
  let verdict = p.scam >= 0.65 ? "scam" : p.scam >= 0.45 ? "suspicious" : p.spam > p.safe ? "spam" : "safe";
  if (signs.some(([, , strong]) => strong) && (verdict === "safe" || verdict === "spam")) verdict = "suspicious";
  const warn = verdict === "scam" || verdict === "suspicious";
  const loud = warn ? Object.entries(p.pull).filter(([w, v]) => v > 0.25 && !STAND_INS.has(w)).sort((a, b) => b[1] - a[1]).slice(0, 7).map(([w]) => w) : [];
  return { verdict, signs: warn ? signs.map(([, text]) => text) : [], words: loud, ...p };
}
