Build an instruction dataset for "Kavach", a small offline model that screens SMS and WhatsApp messages received by people in India and decides whether each one is a scam.

ROW FORMAT

prompt: always exactly these four lines:
Analyze this message for scams.
Channel: <SMS or WhatsApp>
Sender: <sender>
Message: <the message text>

completion: ONLY one single-line minified JSON object. No markdown, no code fences, no text before or after it. Keys in this exact order:
{"verdict":"<scam|suspicious|spam|safe>","scam_type":"<type>","red_flags":["<flag>",...],"advice":"<one short sentence>"}

- verdict: "scam" when the message tries to steal money, data or access; "suspicious" when it has some warning signs but is not clearly fraud; "spam" when it is an unwanted but genuine promotion selling something real; "safe" when it is a normal genuine message.
- scam_type: one of kyc_update, otp_fraud, upi_collect_request, fake_job_task, lottery_prize, electricity_bill, courier_customs, digital_arrest, investment_trading, loan_app, fake_customer_care, refund_cashback, impersonation_family, other_scam, none. Use "none" for every spam and safe message. For suspicious messages use the closest type.
- red_flags: up to 4 short lowercase phrases taken from what is actually in the message, for example "asks to share otp", "urgent deadline", "unofficial link", "personal number claims to be bank", "upfront fee", "unrealistic reward", "asks to enter upi pin to receive money", "threat of arrest or account block", "unknown foreign number". Use an empty list [] for spam and safe messages.
- advice: one short sentence in simple English that tells the reader what to do, for example "Do not share the OTP; your bank never asks for it." For safe messages say why it looks genuine and any normal precaution. For spam say it is a promotion and how to stop it if unwanted.

LABEL MIX
- 40% scam, 15% suspicious, 10% spam, 35% safe.
- Spread scams across all scam types above. Give extra weight to kyc_update, otp_fraud, upi_collect_request, fake_job_task, digital_arrest, electricity_bill and courier_customs, which are the most common in India.

LANGUAGE MIX (message text only; the JSON completion is always in English)
- 40% English
- 30% Hinglish (Hindi written in Latin script, mixed with English)
- 15% Tanglish (Tamil written in Latin script, mixed with English)
- 10% Hindi in Devanagari script
- 5% Tamil in Tamil script

REALISM
- Indian context: rupees (₹ or Rs), UPI, Aadhaar, PAN, KYC, Indian names, cities, banks, telecom operators, courier companies, electricity boards, job portals.
- Senders: genuine business SMS use DLT headers such as VM-HDFCBK, AD-SBIBNK, JD-AIRTEL, VK-AMAZON, BZ-SWIGGY. Scam SMS usually come from a 10-digit mobile number (+91 followed by 10 digits) or an odd header. WhatsApp senders are a +91 number, a saved contact name such as "Amma" or "Ravi Office", or a foreign number (+92, +84, +62, +855, +1).
- Scam links use clearly fictional look-alike domains (for example sbi-kyc-verify.in-update.co, bit.ly/xxxx style short links). Genuine messages use the brand's official style or no link.
- Phone numbers must be random and fictional.
- In about 15% of rows, write links as <URL> and phone numbers as <PHONE_NUMBER>, and use "unknown" as the sender, the way publicly reported messages are anonymised.
- Vary length from a few words to 4 sentences; keep every message under 400 characters.
- The prompt must never reveal the label (no words like "scam" or "safe" added by the writer). Scams often have urgency, odd capitalisation and small spelling mistakes; some scams are polished and professional.

HARD CASES (at least 25% of rows)
- Genuine messages that look alarming: real OTP messages that say "do not share", real debit alerts, real bill reminders from official senders, real courier delivery updates, a real bank telling you to complete KYC at a branch.
- Scams that look genuine: polished messages imitating a bank or government department, a relative asking for urgent money from a new number, a job offer with a professional tone that asks for a registration fee.
- Suspicious but not clearly fraud: an unknown number asking to call back, a short link with no other context, an unexpected prize with no request yet.

SAFE MESSAGES should include: bank transaction alerts, genuine OTPs, delivery and order updates, appointment reminders, recharge and bill reminders from official senders, promotional offers from known brands, and ordinary chats from family, friends and colleagues.

QUALITY
- Every label must be correct for the message. Spam and safe messages must have scam_type "none" and red_flags [].
- No two messages may be near-identical. Vary names, amounts, banks, brands, cities, scam stories and wording.
- The completion must always be valid JSON that a strict JSON parser accepts.
