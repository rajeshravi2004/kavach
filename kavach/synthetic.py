"""Synthetic Indian code-mixed data from Adaption Invent, one request per bucket.

A bucket is one verdict in one language (e.g. "safe messages in Tanglish").
Each bucket's request fills {bucket} in prompts/dataset_prompt.md.
"""
from collections import defaultdict

from .api import State, confirm_spend, to_json, wait_for_dataset
from .config import DATA_DIR, DATASET_PROMPT_FILE, JOB_VERSION, SYNTHETIC_BUCKETS, Bucket
from .dataset import Example, load_examples, save_examples
from .schema import normalize_scam_type, parse_prediction


def _normalized(completion: str) -> str:
    """Map free-text scam types onto the fixed list; leave unparseable rows for the audit to catch."""
    pred = parse_prediction(completion)
    return normalize_scam_type(pred).to_json() if pred else completion

LANGUAGES = {
    "english": "Every message is written in Indian English.",
    "hinglish": (
        "Every message is written in HINGLISH: Hindi written in Latin script, mixed with English, the way "
        "people in North India text. Example style: \"Aapka SBI account aaj block ho jayega, turant KYC "
        "update karein\" or \"Bhai kal office aa raha hai kya?\". Do not write plain English."
    ),
    "tanglish": (
        "Every message is written in TANGLISH: Tamil written in Latin script, mixed with English, the way "
        "people in Tamil Nadu text. Example style: \"Unga account block aagum, udane KYC update pannunga\" "
        "or \"Da, naalaiku meeting irukka?\". Do not write plain English."
    ),
    "hindi": "Every message is written in Hindi using Devanagari script (English brand names and numbers allowed).",
    "tamil": "Every message is written in Tamil using Tamil script (English brand names and numbers allowed).",
}

VERDICTS = {
    "scam": (
        "Every message is a SCAM (verdict \"scam\"). Spread them evenly across these scam types, using each "
        "roughly equally: kyc_update, otp_fraud, upi_collect_request, fake_job_task, lottery_prize, "
        "electricity_bill, courier_customs, digital_arrest, investment_trading, loan_app, fake_customer_care, "
        "refund_cashback, impersonation_family. Include some polished, professional-looking scams."
    ),
    "safe": (
        "Every message is GENUINE (verdict \"safe\", scam_type \"none\", red_flags []). Mix: bank debit/credit "
        "alerts, genuine OTP messages that say not to share them, delivery and order updates, appointment and "
        "bill reminders from official senders, a real bank asking you to complete KYC at a branch, real "
        "recruitment notices that say no fee is charged, and ordinary chats with family, friends and colleagues. "
        "At least half should look alarming at first glance but be genuine."
    ),
    "suspicious": (
        "Every message is SUSPICIOUS (verdict \"suspicious\"): it has warning signs but is not clearly fraud, "
        "for example an unknown number asking you to call back, a short link with no context, an unexpected "
        "refund or prize with no request yet, or a vague message about your account. Use the closest scam_type."
    ),
    "spam": (
        "Every message is SPAM (verdict \"spam\", scam_type \"none\", red_flags []): an unwanted but genuine "
        "promotion selling something real, such as sale offers, recharge plans, food delivery discounts, "
        "real-estate or coaching ads, from brand senders or business numbers. No fraud."
    ),
}


def bucket_prompt(bucket: Bucket) -> str:
    instructions = f"{VERDICTS[bucket.verdict]}\n{LANGUAGES[bucket.language]}"
    text = DATASET_PROMPT_FILE.read_text(encoding="utf-8").strip().replace("{bucket}", instructions)
    if len(text) > 10_000:
        raise SystemExit(f"Prompt for {bucket.name} is {len(text)} chars; the API limit is 10,000.")
    return text


def _invent(client, bucket: Bucket, **extra):
    return client.datasets.invent(
        rows=bucket.rows,
        name=f"kavach-{bucket.name}",
        dataset_prompt=bucket_prompt(bucket),
        training_type="instruction_dataset",
        **extra,
    )


def estimate(client, model_id: str) -> None:
    """Price every bucket and check the training model id. Free."""
    totals, available = defaultdict(float), 0.0
    for bucket in SYNTHETIC_BUCKETS:
        quote = _invent(client, bucket, estimate=True)
        if not quote.estimate:
            raise SystemExit("The server did not treat this as an estimate. Stopping.")
        totals[bucket.split] += quote.estimated_credits
        available = quote.available_credits
    for split, credits in totals.items():
        rows = sum(b.rows for b in SYNTHETIC_BUCKETS if b.split == split)
        print(f"{split:<16} {rows:>5} rows in {sum(b.split == split for b in SYNTHETIC_BUCKETS)} buckets"
              f"  ->  {credits:,.1f} credits")
    total = sum(totals.values())
    print(f"\nSynthetic data total: {total:,.1f} credits")
    print(f"Available now:        {available:,.1f} credits")
    print(f"Left after data:      {available - total:,.1f} credits")
    print(f"\nTraining model '{model_id}' available: {model_id in to_json(client.autoscientist.list_models())}")


def generate(client, state: State, split: str, confirmed: bool) -> None:
    """Start every bucket of a split at once, then wait for and download each one."""
    buckets = [b for b in SYNTHETIC_BUCKETS if b.split == split]
    for bucket in buckets:  # launch all first so Adaption works on them in parallel
        key = f"dataset.{bucket.name}"
        if state.get(key).get("id"):
            continue
        confirm_spend(confirmed, f"Generating {split}")
        job = _invent(client, bucket, idempotency_key=f"kavach-{bucket.name}-{JOB_VERSION}")
        state.update(key, id=job.id)
        print(f"Started {bucket.name} ({bucket.rows} rows): {job.id}")

    examples = []
    for bucket in buckets:
        key = f"dataset.{bucket.name}"
        dataset_id = state.get(key)["id"]
        record = wait_for_dataset(client, dataset_id)
        state.update(key, status=record.status, rows=record.row_count)
        raw_path = DATA_DIR / "raw" / "invent" / f"{bucket.name}.jsonl"
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        client.datasets.download(dataset_id, file_format="jsonl").write_to_file(raw_path)
        rows = load_examples(f"raw/invent/{bucket.name}")
        examples += [Example(ex.prompt, _normalized(ex.completion), f"synthetic:{bucket.verdict}:{bucket.language}")
                     for ex in rows]
        print(f"{bucket.name}: {len(rows)} rows")
    save_examples(split, examples)
