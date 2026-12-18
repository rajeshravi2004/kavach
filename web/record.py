"""Record the fine-tuned model's real answers to the example messages on the web page.

    .venv\\Scripts\\python web\\record.py      # writes web/site/examples.json

The messages were written for the page (they are not from the training or test data).
Answers are saved exactly as the model gives them, including its mistakes.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from kavach.predictors import make_predictor  # noqa: E402
from kavach.schema import build_prompt  # noqa: E402

OUT = Path(__file__).resolve().parent / "site" / "examples.json"
# (language, truth as a person would judge it, channel, sender, message)
MESSAGES = [
    ("English", "scam", "SMS", "+91 98XXX 41207", "Dear customer, your SBI account will be blocked today. Update your PAN card immediately to continue net banking: http://sbi-kyc-verify.top/pan"),
    ("Hinglish", "scam", "SMS", "+91 70XXX 88214", "Aapka bijli connection aaj raat 9:30 baje kaat diya jayega kyunki pichhle mahine ka bill update nahi hua. Turant electricity officer ko call karein 89XXXXXX21"),
    ("Tanglish", "scam", "WhatsApp", "+91 63XXX 10958", "Veetla irundhe daily 3000 to 8000 sambadhikalam! YouTube video like panna podhum. Registration fee 499 mattum. Ippove indha link la join pannunga: http://t-me-job.xyz"),
    ("Hindi", "scam", "WhatsApp", "+92 30XX 771204", "बधाई हो! आपका नंबर KBC लकी ड्रॉ में चुना गया है। आपने 25 लाख रुपये जीते हैं। इनाम लेने के लिए 8,500 रुपये टैक्स इस खाते में जमा करें।"),
    ("Tamil", "scam", "SMS", "+91 81XXX 55310", "உங்கள் வங்கி கணக்கு முடக்கப்பட்டுள்ளது. மீண்டும் செயல்படுத்த உடனே இந்த லிங்கில் OTP ஐ உள்ளிடவும்: http://bank-verify.info"),
    ("English", "scam", "WhatsApp", "+91 84XXX 20193", "This is Inspector Sharma, Mumbai Crime Branch. A parcel with drugs was booked with your Aadhaar. You are under digital arrest. Do not tell anyone. Join the video call now and transfer Rs 2,00,000 for verification."),
    ("Hinglish", "scam", "WhatsApp", "+91 99XXX 34170", "Hi Mummy, mera phone kharab ho gaya hai, ye mera naya number hai. Urgent 15000 chahiye, is UPI pe bhej do, shaam ko wapas kar dunga"),
    ("English", "safe", "WhatsApp", "Priya", "Hey, reached home. Can you send me the notes from today's class when you are free? No hurry."),
    ("Tanglish", "safe", "WhatsApp", "Appa", "Ma, naan bus la irukken, 7 manikku veetuku vandhuduven. Paal vaangitu varava?"),
    ("English", "safe", "SMS", "VM-HDFCBK", "Rs 1,250.00 debited from A/c XX4471 on 12-12-26 to RAVI STORES via UPI. Not you? Call 18002586161."),
    ("English", "safe", "SMS", "AX-IRCTCi", "PNR 4512398765, Train 12635, 17-12-26, MS to MDU, S4 23 confirmed. Departure 13:40. Happy journey."),
    ("English", "spam", "SMS", "JD-MYNTRA", "End of season sale! Flat 50-80% off on 5000+ styles. Shop now on the Myntra app. T&C apply."),
]


def main():
    predict = make_predictor("finetuned")
    rows = []
    for language, truth, channel, sender, message in MESSAGES:
        started = time.time()
        raw = predict([build_prompt(message, channel, sender)])[0].strip()
        rows.append({"language": language, "truth": truth, "channel": channel, "sender": sender, "message": message,
                     "raw": raw, "seconds": round(time.time() - started, 1)})
        print(truth, "|", message[:50], "\n   ->", raw, flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
