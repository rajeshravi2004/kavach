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

// What makes a message look like a scam, in words a person can check for themselves.
// STRONG: never called safe. CLEAR: enough to back up the word scores. SOFT: genuine messages do this too.
const SOFT = 0, CLEAR = 1, STRONG = 2;
const AMOUNT = String.raw`(?:₹|\brs\b|\binr\b|\brupees?\b|\bmoney\b|\bcash\b|<number>|(?<!\bto |[\d,])\d{3,6}\b|\b\d+ ?k\b)`;
const MONEY = new RegExp([
  String.raw`(?<!not |never |n't )\b(?:send|transfer(?! of)|lend|give|borrow|need|gpay|pay (?:me|back))\b[^.!?\n]{0,30}${AMOUNT}`,
  String.raw`(?:₹|\brs\b|\brupaye\b|\bpais[ae]\b|\d{3,6}\b)[^.!?\n]{0,30}\b(?:bhej(?:o|na|iye|ein|en)?(?! ?di)|de ?(?:do|dena|de)|(?:transfer|upi|gpay) kar(?! di)\w*|chahiye|udhaar)\b`,
  String.raw`(?:₹|\brs\b|\bpanam\b|\bkaasu\b|\d{3,6}\b)[^.!?\n]{0,30}\b(?:anuppu\w*|anuppa|venum|(?:send|gpay|transfer) pannu\w*|kudu\w*)\b`,
  String.raw`(?:पैसे|पैसा|रुपये|रुपए|₹|\d{3,6})[^।.!?\n]{0,30}(?:भेज(?! दि)|दे दो|उधार|चाहिए|ट्रांसफर कर(?! दि))`,
  String.raw`(?:பணம்|ரூபாய்|காசு|₹|\d{3,6})[^.!?\n]{0,30}(?:அனுப்பு|அனுப்பவும்|அனுப்ப முடியுமா|வேண்டும்|வேணும்|தேவை)`,
].join("|"), "i");
const LINK = /<url>|https?:|www\.|\bclick\b[^.!?\n]{0,20}\b(here|below|link)\b|\blink\b|लिंक|லிங்க்/i;
const CALL = /<phone_number>|\+?\d[\d\s-]{8,}\d|\bcall (us|back|on)\b|\bcustomer care\b/i;
const SIGNS = [
  [STRONG, /\b(digital(ly)? arrest|arrest warrant)\b|डिजिटल अरेस्ट|டிஜிட்டல் (அரெஸ்ட்|கைது)/i, "It talks about an arrest. Police never arrest anyone over a call, and “digital arrest” does not exist."],
  [STRONG, /\b(enter|type|put|use|share|daal\w*|dal\w*)\b.{0,25}\b(upi|mpin|atm)?\s*pin\b.{0,50}\b(receive|get|accept|claim|money|cashback|refund)/i, "It asks for your PIN so that you can receive money. You never need a PIN to receive money."],
  [STRONG, /(?<!not |never |n't )\b(share|send|tell|forward|give)\b(?! (it|this|the code|your otp|otp) (with|to) (any|no))[^.!]{0,30}\b(otp|code|cvv|password)\b|\bOTP (batao|bata|bhejo|sollunga|anuppunga)\b|OTP (உள்ளிடவும்|சொல்லுங்கள்|அனுப்பவும்)|ओटीपी (बताएं|बताइए|भेजें)/i, "It asks for a code. Anyone who has your code can get into your account."],
  [STRONG, /\b(guarantee\w*|assured|sure.?shot)\b.{0,30}\b(profit|return|income)|\b\d{2,}\s?% (profit|return)|double your money/i, "It promises a sure profit. No real investment can."],
  [STRONG, /\b(processing|registration|file|joining|service|release)\s?(fee|charge|tax)|प्रोसेसिंग फीस|रजिस्ट्रेशन फीस|फाइल चार्ज|பதிவு கட்டணம்/i, "It wants a fee first. Prizes, loans and jobs that ask you to pay first are not real."],
  [CLEAR, /\b(won|winner|lottery|lucky draw|prize|award)\b|लॉटरी|लकी ड्रॉ|जीत|லாட்டரி|பரிசு/i, "It says you won something. You cannot win a contest you never entered."],
  [CLEAR, /\b(new number|naya number|pudhu number|phone (is )?(broke\w*|lost|damaged)|phone toot)\b|नया नंबर|புது நம்பர்/i, "It claims to be someone you know on a new number. Call their old number to check."],
  [CLEAR, /\b(police|cbi|customs|crime branch|narcotics|trai|income tax|hmrc|irs|court case)\b|पुलिस|कस्टम|போலீஸ்|காவல்துறை|சுங்க/i, "It says it is from the police, customs or another government office. Check with that office yourself, on its official number."],
  [CLEAR, /\b(parcel|package|courier|shipment|delivery)\b[^!?\n]{0,80}\b(customs|held|hold|detained|atka|fail\w*|missed|could ?n[o']t|unable|incomplete|return\w*|redeliver\w*|reschedul\w*|unpaid)\b|\bredeliver\w*/i, "It says a parcel is stuck. Check in the shop's or courier's own app."],
  [CLEAR, /\b(verify|confirm|update|submit|validate|re-?activate|unlock)\b[^.!?\n]{0,45}\b(account|identity|yourself|details|documents|billing|payment|pan|aadhaa?r|card|information|number)\b/i, "It asks you to confirm account or personal details. Do that only in the company's own app."],
  [CLEAR, /\b(new device|log ?in attempt|unusual|unauthori[sz]ed|suspicious (login|activity|transaction)|was this you|did ?n[o']t (login|recogni[sz]e))\b/i, "It worries you about a login or payment you do not know. Check in your bank's or company's own app."],
  [CLEAR, /\b(block\w*|suspend\w*|disconnect\w*|deactivat\w*|terminat\w*|clos(ed|ure)|on hold|freez\w*|frozen|expire[ds]?|band ho|kat jayeg\w*|cut (aagum|ho))\b|बंद हो|काट दी|काट दिया|முடக்க|துண்டிக்க/i, "It threatens to cut off or block something."],
  [CLEAR, /\b(refund|cashback|bonus|grant|relief payment|compensation|rebate|eligible to (receive|claim)|unclaimed)\b|कैशबैक|रिफंड/i, "It offers you money. If a refund is real, it reaches your account without you doing anything."],
  [CLEAR, /\bby mistake\b|\bgalti se\b|गलती से|தவறுதலாக/i, "It says something was sent to you by mistake. This is a common trick to make you send money or a code."],
  [CLEAR, /\bkyc\b|केवाईसी/i, "It mentions KYC. Banks do not update KYC through a link in a message."],
  [CLEAR, /\b(bit\.ly|tinyurl|cutt\.ly|t\.ly|rb\.gy|is\.gd|shorturl)\b|https?:\/\/\S*\.(xyz|top|online|site|club|live|shop|info)\b|\b[a-z]+-[a-z-]+(\.|\[\.\])(in|com|org|net|xyz|top|online|site|info)\b/i, "The link hides or imitates a real website's name."],
  [CLEAR, /\bwork from home\b|\bhome based job\b|\bpart.?time (job|work)\b|\bghar baithe\b|घर बैठे|வீட்டில் இருந்தே|\bearn\b.{0,30}\b(daily|per day|a day)\b/i, "It offers easy money for little work."],
  [CLEAR, /\b(loan|credit card|card)\b[^.!?\n]{0,40}\b(approved|pre-?approved|pre-?qualified|no (income )?doc\w*|ready)\b/i, "It offers a loan or card you may not have asked for. Check in the bank's own app."],
  [SOFT, MONEY, "It asks for money. Scammers copy a friend's name and photo, or break into their account, and then ask for quick money."],
  [SOFT, /\b(urgent\w*|emergency|asap|quickly|immediately|within \d+ (hour|hr|min)\w*|tonight|turant|jaldi|seekiram|last chance|udane?)\b|\b(send|pay|click|call|transfer|act)\b[^.!?\n]{0,40}\bnow\b|तुरंत|जल्दी|உடனே|உடனடி|அவசர|சீக்கிர/i, "It rushes you, so that you do not stop to check."],
  [SOFT, LINK, "It wants you to open a link. Open the company's own app or website instead."],
  [SOFT, CALL, "It gives you a number to call. Find the number on the company's own website instead."],
];
// Words too ordinary to point at.
const COMMON = new Set("hello hey hii ok okay yes thanks a an and are as at be by call can customer dear do for from has have hi i if in is it me my no not of ok on or our please sir so that the this to us was we will with you your and am aap aapka aapke hai ho ka ke ki ko main me mein par se indha unga ungal இந்த உங்கள் ஒரு आपका आपके है हो का के की को में से पर".split(" "));

// "unsure" means the words alone cannot settle it. A warning always comes with a reason.
export function judge(message, check) {
  const p = check(message);
  const signs = SIGNS.filter(([, pattern]) => pattern.test(message));
  const level = Math.max(-1, ...signs.map(([l]) => l));
  const asksMoney = signs.some(([, pattern]) => pattern === MONEY);
  const contact = signs.some(([, pattern]) => pattern === LINK || pattern === CALL);
  let verdict = p.scam >= 0.65 ? "scam" : p.scam >= 0.45 ? "suspicious" : p.spam > p.safe ? "spam" : "safe";
  if (level === STRONG && (verdict === "safe" || verdict === "spam")) verdict = "suspicious";
  if (level < CLEAR && !contact) {
    const warned = verdict === "scam" || verdict === "suspicious";
    if (warned) verdict = p.scam >= 0.9 ? "suspicious" : "unsure";
    else if (asksMoney && (verdict === "safe" || words(message).length <= 12)) verdict = "unsure";
  }
  const explain = verdict !== "safe" && verdict !== "spam";
  const loud = explain ? Object.entries(p.pull).filter(([w, v]) => v > 0.25 && !STAND_INS.has(w) && !COMMON.has(w)).sort((a, b) => b[1] - a[1]).slice(0, 7).map(([w]) => w) : [];
  const why = explain ? signs.map(([, , text]) => text) : [];
  if (explain && !why.length) why.push(loud.length ? `It uses words often seen in scam messages: ${loud.slice(0, 4).map((w) => `“${w}”`).join(", ")}.` : "Its wording is close to scam messages the checker has learned from.");
  return { verdict, asksMoney, signs: why, words: loud, ...p };
}
