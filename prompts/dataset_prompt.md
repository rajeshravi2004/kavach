Build an instruction dataset for "Kavach", a small offline model that screens SMS and WhatsApp messages received by people in India and decides whether each one is a scam.

THIS REQUEST
{bucket}

ROW FORMAT

prompt: always exactly these four lines:
Analyze this message for scams.
Channel: <SMS or WhatsApp>
Sender: <sender>
Message: <the message text>

completion: ONLY one single-line minified JSON object. No markdown, no code fences, no text before or after it. Keys in this exact order:
{"verdict":"<scam|suspicious|spam|safe>","scam_type":"<type>","red_flags":["<flag>",...],"advice":"<one short sentence>"}

- verdict: "scam" = tries to steal money, data or access; "suspicious" = some warning signs but not clearly fraud; "spam" = unwanted but genuine promotion selling something real; "safe" = a normal genuine message.
- scam_type: one of kyc_update, otp_fraud, upi_collect_request, fake_job_task, lottery_prize, electricity_bill, courier_customs, digital_arrest, investment_trading, loan_app, fake_customer_care, refund_cashback, impersonation_family, other_scam, none. Use "none" for every spam and safe message.
- red_flags: up to 4 short lowercase English phrases naming warning signs really present in the message. Use [] for spam and safe messages.
- advice: one short sentence in simple English telling the reader what to do.
- The completion is always in English, whatever the language of the message.

REALISM
- Indian context: rupees (₹ or Rs), UPI, Aadhaar, PAN, KYC, Indian names, cities, banks, telecom operators, courier companies, electricity boards, job portals.
- Genuine business SMS use DLT headers such as VM-HDFCBK, AD-SBIBNK, JD-AIRTEL, VK-AMAZON, BZ-SWIGGY, JM-IRCTC. Scam SMS usually come from a +91 10-digit mobile number or an odd header. WhatsApp senders are a +91 number, a saved contact name such as "Amma" or "Ravi Office", or a foreign number (+92, +84, +62, +855, +1).
- Scam links use fictional look-alike domains or short links. Genuine messages use the brand's official style or no link.
- Phone numbers must be random and fictional.
- In about 15% of rows write links as <URL> and phone numbers as <PHONE_NUMBER> and use "unknown" as the sender.
- Vary length from a few words to 4 sentences; keep every message under 400 characters.
- The message text must never reveal the label.

QUALITY
- Every label must be correct for the message.
- No two messages may be near-identical. Vary names, amounts, banks, brands, cities, stories and wording.
- The completion must be complete, valid JSON that a strict JSON parser accepts.
