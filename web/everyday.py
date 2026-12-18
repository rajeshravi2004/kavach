"""Everyday Indian messages, written by hand for the website's checker.

The main training set has few genuine bank, bill and delivery alerts in the Indian style,
so a checker trained on it alone flags them. {slots} are filled in at random.
None of these are in web/tries.json or in any test set.
"""
import random

SLOTS = {
    "bank": ["HDFC Bank", "ICICI Bank", "SBI", "Axis Bank", "Canara Bank", "Indian Bank", "Kotak Bank", "IOB", "PNB", "Union Bank", "Federal Bank"],
    "shop": ["SWIGGY", "ZOMATO", "Flipkart", "BigBasket", "Saravana Stores", "DMart", "RELIANCE SMART", "Murugan Idli Shop", "IRCTC", "BMTC", "Apollo Pharmacy"],
    "upi": ["raja@okicici", "sri.stores@ybl", "q12345@paytm", "anand@oksbi", "teashop@upi"],
    "who": ["RAVI K", "PRIYA S", "WIPRO LTD", "TCS", "SURESH KUMAR", "ZOHO CORP", "MEENA R"],
    "tel": ["Jio", "Vi", "BSNL", "ACT Fibernet", "Airtel"],
    "n": ["Rs.240.00", "Rs 1,820", "INR 3,500.00", "Rs.12,000", "Rs 99.00", "INR 780", "₹450"],
    "d": ["03-11-26", "14/10/2026", "5 Nov", "28-Oct-26", "09 Sep 2026"],
    "name": ["Karthik", "Divya", "Arun", "Lakshmi", "Rahul", "Sneha", "Imran"],
}
SAFE = """{n} debited from {bank} A/c XX2210 on {d} at {shop}. Avl Bal {n}. If not done by you, call the number on the back of your card.
{bank}: Your a/c no. XXXX7781 is debited for {n} on {d} and credited to {upi} (UPI Ref no 512345678901).
Sent {n} from {bank} A/C *3391 to {who} on {d}. Ref 530912345678. Not you? Call the bank.
Dear Customer, {n} credited to your A/c XX9032 on {d} through UPI from {who}. Ref No 612312345678 -{bank}
Your {bank} A/c XX5510 has been credited with {n} on {d} by IMPS from {who}. Available balance is {n}.
Salary of {n} credited to your account XX8812 on {d}. -{bank}
Thank you for using your {bank} Card ending 3321 for {n} at {shop} on {d}.
ATM withdrawal of {n} from A/c XX4410 on {d}. Available balance {n}. {bank}
Your {bank} credit card statement for card ending 9012 is ready. Total due {n}, minimum due {n}, due date {d}.
Payment of {n} received for your {bank} credit card ending 9012 on {d}. Thank you.
EMI of {n} for your loan a/c XX771 will be debited on {d}. Please keep enough balance. -{bank}
Your {tel} bill of {n} is ready. Due date {d}. Ignore if already paid.
Hi, your {tel} postpaid bill dated {d} is {n}. Pay in the {tel} app or at any store.
Recharge of {n} is successful for your {tel} number. Validity 28 days, 2GB per day.
Your {tel} plan expires on {d}. Recharge in the app to keep using data.
Dear consumer, your electricity bill for this month is {n}, due on {d}. Pay at the board's office or official website.
Payment of {n} received for your electricity service connection. Receipt no 55123. Thank you.
Gas cylinder booking confirmed. Booking no 221198. Amount payable {n}. Share the delivery code only with the delivery person.
123456 is the OTP to log in to {shop}. Valid for 5 minutes. Never share it with anyone, our staff will not ask for it.
OTP is 881201 for your {bank} transaction of {n} at {shop}. Do not share it with anyone.
Use 4455 as your login code for {tel}. Do not share this code.
Your {shop} order has been shipped and will arrive by {d}. Track it in the app.
Your {shop} order is delivered. Rate your experience in the app.
{shop}: {name} is on the way with your order. 
Refund of {n} for your {shop} order has been processed. It will reach your bank account in 5 to 7 days.
PNR 4122334455, train 12635, {d}, coach B2, berth 31. Chart prepared. Have a safe journey.
Your bus ticket from Chennai to Madurai on {d} is confirmed. Seat L4. Boarding point Koyambedu 9:45 PM.
Reminder: your appointment at the dental clinic is on {d} at 5 PM. Call us if you want to change it.
Your lab report is ready. Please collect it from the reception. 
Dear parents, the PTA meeting is on {d} at 10 AM in the school hall.
Exam hall tickets can be collected from the college office from {d}.
Your Aadhaar update request is completed. Download it from the UIDAI website.
Your EPF contribution of {n} for this month has been received. -EPFO
Hi {name}, can you lend me {n}? I'll give it back on salary day.
{name}, please transfer my share of the rent today, {n}. Thanks!
I paid {n} for dinner, send me your half on gpay when you get time.
Hey {name}, are we still meeting at the mall today?
Happy birthday {name}! Have a wonderful year ahead.
Please find the notes I promised, see you in class tomorrow {name}.
Call me when you are free, nothing urgent.
Team, the review is moved to 4 PM. Please update your status before that.
माँ, मैं घर पहुँच गया हूँ, खाना खा लिया है।
पापा, बस लेट है, एक घंटे में पहुँचूँगी।
कल सुबह दस बजे ऑफिस में मिलते हैं।
भाई, दूध और सब्ज़ी लेते आना।
आपके खाते XX2210 में {n} जमा हुए हैं। दिनांक {d}। -{bank}
आपके खाते XX3391 से {n} निकाले गए हैं। अगर आपने नहीं किया तो बैंक को कॉल करें। -{bank}
आपकी ट्रेन समय पर चल रही है। शुभ यात्रा।
जन्मदिन की बहुत बहुत शुभकामनाएँ {name}!
அம்மா, நான் வீட்டுக்கு வந்துட்டேன், சாப்பிட்டேன்.
மழை பெய்யுது, குடை எடுத்துட்டு போ.
மாலை ஆறு மணிக்கு கோவில்ல பாக்கலாம்.
உங்கள் கணக்கு XX2210-ல் {n} வரவு வைக்கப்பட்டது. தேதி {d}. -{bank}
உங்கள் மின் கட்டணம் {n}. கடைசி தேதி {d}. மின்வாரிய அலுவலகத்தில் செலுத்தலாம்.
இனிய பிறந்தநாள் வாழ்த்துக்கள் {name}!
Bhai exam kaisa gaya? Shaam ko milte hai.
Mummy khana bana diya kya? Main 8 baje tak aa jaunga.
Yaar kal {n} de dena, petrol ke liye diye the.
Aapke account XX2210 se {n} debit hue hai {d} ko. Balance {n}. -{bank}
Dei nalaiku class iruka? Illana padathuku polam.
Anna, {n} gpay panniten, paathutu sollunga.
Amma maathirai saaptiya? Naan 7 manikku varuven.""".splitlines()
SCAM = """Join our private trading group on WhatsApp. Daily sure-shot stock tips, double your money in one week. Start with {n}.
Our expert gives guaranteed returns on crypto and IPO. Invest {n} today and withdraw 5 times in a week. Few seats only.
SEBI approved tips, 200% profit every month, no loss. Add me on Telegram to invest.
Hello, by mistake my code went to your number. Please send me that code.
I sent a 6 digit number to your phone by mistake, kindly forward it to me, it is urgent.
Sir I am calling from {bank}, please tell the OTP to stop the wrong transaction on your card.
I have sent {n} to you by mistake on UPI, please return it to this number {upi}.
Accept the collect request and enter your UPI PIN to receive {n}.
Scan this QR code and enter your PIN to get {n} cashback from {shop}.
Your parcel has illegal items. Customs officer will call. Pay the fine of {n} to avoid arrest.
TRAI: your mobile number will be disconnected in 2 hours for illegal activity. Press 9 to talk to the police officer.
आपके नाम पर अवैध पार्सल पकड़ा गया है। गिरफ्तारी से बचने के लिए तुरंत {n} भेजें।
बिना कागज़ात के तुरंत लोन। पहले {n} प्रोसेसिंग फीस जमा करें।
बधाई हो! आपने लकी ड्रॉ में कार जीती है। टैक्स के लिए {n} जमा करें।
घर बैठे रोज़ {n} कमाएँ। रजिस्ट्रेशन फीस भेजें और टेलीग्राम पर जुड़ें।
உங்கள் மின் இணைப்பு இன்று இரவு துண்டிக்கப்படும். உடனே இந்த எண்ணை அழைக்கவும்.
வீட்டில் இருந்தே தினமும் {n} சம்பாதிக்கலாம். பதிவு கட்டணம் {n} அனுப்பவும்.
உங்களுக்கு லாட்டரியில் பரிசு விழுந்துள்ளது. பெற {n} வரி செலுத்தவும்.
Ungalukku loan ready, document venam. Mudhalla {n} fees anuppunga.
Aapka bijli connection aaj raat kat jayega, turant is number par call karo.""".splitlines()


def rows(copies: int = 4, seed: int = 7) -> list[tuple[str, str, str]]:
    rng = random.Random(seed)
    out = []
    for verdict, lines in (("safe", SAFE), ("scam", SCAM)):
        for line in lines:
            made = set()
            for _ in range(copies if "{" in line else 1):
                text = line
                for slot, values in SLOTS.items():
                    while "{" + slot + "}" in text:
                        text = text.replace("{" + slot + "}", rng.choice(values), 1)
                made.add(text)
            out += [(text, verdict, "everyday") for text in sorted(made)]
    return out
