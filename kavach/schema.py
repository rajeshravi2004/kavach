"""The model's input template and output contract.

Training data, evaluation and the demo all go through this module, so the
format the model is trained on is exactly the format it is tested and used on.
"""
import json
import re
from dataclasses import asdict, dataclass, field

VERDICTS = ("scam", "suspicious", "spam", "safe")
FLAGGED = {"scam", "suspicious"}  # verdicts that warn the user of danger
SCAM_TYPES = (
    "kyc_update", "otp_fraud", "upi_collect_request", "fake_job_task", "lottery_prize",
    "electricity_bill", "courier_customs", "digital_arrest", "investment_trading", "loan_app",
    "fake_customer_care", "refund_cashback", "impersonation_family", "other_scam", "none",
)

PROMPT_HEADER = "Analyze this message for scams."

# Given to models that were NOT fine-tuned (base model, large hosted model)
# so the comparison is fair: they are told the exact output contract.
ZERO_SHOT_INSTRUCTIONS = f"""You screen SMS and WhatsApp messages received in India for scams.
Reply with ONLY one minified JSON object, no other text:
{{"verdict":"scam|suspicious|spam|safe","scam_type":"<type>","red_flags":["..."],"advice":"<one short sentence>"}}
verdict: scam = tries to steal money, data or access; suspicious = warning signs but not clearly fraud;
spam = unwanted but genuine promotion; safe = a normal genuine message.
scam_type is one of: {", ".join(SCAM_TYPES)}. Use "none" and [] for spam and safe messages.
<URL> and <PHONE_NUMBER> mean a link or phone number was hidden."""


def build_prompt(message: str, channel: str = "SMS", sender: str = "unknown") -> str:
    return f"{PROMPT_HEADER}\nChannel: {channel}\nSender: {sender}\nMessage: {message.strip()}"


def extract_message(prompt: str) -> str:
    return prompt.split("Message:", 1)[-1].strip()


@dataclass
class Prediction:
    verdict: str
    scam_type: str = ""
    red_flags: list = field(default_factory=list)
    advice: str = ""

    @property
    def flagged(self) -> bool:
        return self.verdict in FLAGGED

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, separators=(",", ":"))


def parse_prediction(text: str, repair: bool = False) -> Prediction | None:
    """Parse model output into a Prediction; None if it breaks the contract.

    repair=True also accepts an answer that is complete except for the final
    closing brace (small models sometimes stop one token early). Evaluation
    applies it to every system alike and reports the strict rate separately.
    """
    obj = _json_object(text or "", repair)
    if not isinstance(obj, dict) or obj.get("verdict") not in VERDICTS:
        return None
    flags = obj.get("red_flags")
    return Prediction(
        verdict=obj["verdict"],
        scam_type=str(obj.get("scam_type", "")),
        red_flags=[str(f) for f in flags] if isinstance(flags, list) else [],
        advice=str(obj.get("advice", "")),
    )


def _json_object(text: str, repair: bool):
    candidates = []
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        candidates.append(match.group(0))
    start = text.find("{")
    if repair and start >= 0:
        candidates.append(text[start:].rstrip() + "}")
    for candidate in candidates:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            continue
    return None


# Generated data sometimes names scam types in free text ("lottery scam",
# "phishing"). Map them onto the fixed list by keyword, first match wins.
_TYPE_KEYWORDS = (
    ("upi_collect_request", ("collect", "upi pin", "upi request")),
    ("digital_arrest", ("arrest", "police", "cbi", "customs officer")),
    ("kyc_update", ("kyc", "pan", "aadhaar", "account block", "account suspension")),
    ("otp_fraud", ("otp",)),
    ("fake_job_task", ("job", "task", "work from home", "part time", "part-time", "recruit")),
    ("lottery_prize", ("lottery", "prize", "kbc", "lucky", "reward", "winner")),
    ("electricity_bill", ("electric", "bijli", "power", "bill")),
    ("courier_customs", ("courier", "parcel", "customs", "delivery", "shipment")),
    ("investment_trading", ("invest", "trading", "crypto", "stock", "share market")),
    ("loan_app", ("loan",)),
    ("refund_cashback", ("refund", "cashback")),
    ("fake_customer_care", ("customer care", "customer support", "helpline", "support")),
    ("impersonation_family", ("impersonat", "family", "relative", "friend", "emergency")),
)


def normalize_scam_type(pred: Prediction) -> Prediction:
    """Force scam_type into SCAM_TYPES (spam/safe -> none, unknown scam -> other_scam)."""
    if pred.verdict in ("safe", "spam"):
        pred.scam_type, pred.red_flags = "none", []
    elif pred.scam_type not in SCAM_TYPES or pred.scam_type == "none":
        text = pred.scam_type.lower()
        pred.scam_type = next((t for t, words in _TYPE_KEYWORDS if any(w in text for w in words)), "other_scam")
    return pred


def contract_problems(pred: Prediction) -> list[str]:
    """Rule checks on a full label (used to audit training data)."""
    problems = []
    if pred.scam_type not in SCAM_TYPES:
        problems.append(f"unknown scam_type '{pred.scam_type}'")
    if pred.verdict in ("safe", "spam") and (pred.scam_type != "none" or pred.red_flags):
        problems.append(f"{pred.verdict} message with scam_type or red_flags")
    if pred.verdict == "scam" and pred.scam_type == "none":
        problems.append("scam with scam_type none")
    if not pred.advice:
        problems.append("empty advice")
    return problems
