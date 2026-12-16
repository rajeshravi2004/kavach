"""Real, human-labelled SMS: a held-out real test set and real training rows.

Verdicts always come from the human labels in the source. For training rows the
large hosted model only fills in scam_type, red_flags and advice.
"""
import csv
import hashlib
import json
import random
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .config import CACHE_DIR, LARGE_MODEL, REAL_SETS, REAL_SOURCE_DIR, REAL_SOURCE_URL, SEED
from .dataset import Example, save_examples
from .schema import SCAM_TYPES, Prediction, build_prompt, contract_problems, parse_prediction

SOURCE_LABEL_TO_VERDICT = {"scam": "scam", "safe": "safe", "spam": "spam"}
INDIA_TERMS = (
    "rs.", "rs ", "inr", "₹", "upi", "aadhaar", "aadhar", "paytm", "phonepe", "gpay", "sbi", "hdfc",
    "icici", "axis", "kotak", "kyc", "pan card", "pan number", "india", "airtel", "jio", "bsnl",
    "vodafone", "electricity", "bijli", "rupee", "lakh", "crore", "income tax", "epfo",
)


# ---------------------------------------------------------------- source

def download_source() -> None:
    """Fetch the source CSVs once (free, ~15 MB)."""
    REAL_SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    for split in ("train", "val", "test"):
        target = REAL_SOURCE_DIR / f"{split}.csv"
        if not target.exists():
            urllib.request.urlretrieve(REAL_SOURCE_URL.format(split=split), target)
            print(f"Downloaded {target}")


def _real_sms(split: str) -> list[dict]:
    path = REAL_SOURCE_DIR / f"{split}.csv"
    if not path.exists():
        raise SystemExit("Real source data missing. Run: python -m kavach real-download")
    with path.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["channel"] == "sms" and r["origin"] == "real"]


def _group(row: dict) -> str:
    """Bucket a source row into the groups used by REAL_*_PLAN."""
    label, text = row["label"], row["text"].lower()
    if label == "scam":
        return "scam_india" if any(t in text for t in INDIA_TERMS) else "scam_other"
    if label == "safe":
        return "safe_personal" if row["family"] == "personal" else "safe_service"
    return label  # spam


def _sample(rows: list[dict], plan: dict[str, int]) -> list[dict]:
    rng = random.Random(SEED)
    picked = []
    for group, wanted in plan.items():
        pool = [r for r in rows if _group(r) == group]
        if len(pool) < wanted:
            print(f"  note: only {len(pool)} real rows for '{group}' (wanted {wanted})")
        picked += rng.sample(pool, min(wanted, len(pool)))
    rng.shuffle(picked)
    return picked


def _prompt(row: dict) -> str:
    return build_prompt(row["text"], channel="SMS", sender="unknown")


def _sample_set(name: str) -> list[dict]:
    split, plan = REAL_SETS[name]
    return _sample(_real_sms(split), plan)


# ---------------------------------------------------------------- real evaluation sets (free)

def build_eval_sets() -> None:
    """Held-out real test and validation sets. Gold labels hold only the human verdict."""
    for name in ("test_real", "val_real"):
        examples = [
            Example(_prompt(r), Prediction(SOURCE_LABEL_TO_VERDICT[r["label"]]).to_json(), f"real:{r['source']}")
            for r in _sample_set(name)
        ]
        save_examples(name, examples)


# ---------------------------------------------------------------- real training rows

TEACHER_INSTRUCTIONS = f"""You write labels for a scam-detection training set of SMS messages received in India.
A human has already decided the verdict for this message; it is final: {{verdict}}.
Reply with ONLY one minified JSON object, no other text:
{{{{"verdict":"{{verdict}}","scam_type":"<type>","red_flags":["..."],"advice":"<one short sentence>"}}}}
- scam_type: one of {", ".join(SCAM_TYPES)}. For a scam pick the closest type (other_scam if none fits).
  For spam and safe messages use "none".
- red_flags: for scam, up to 4 short lowercase phrases naming warning signs that are really in the message.
  For spam and safe messages use [].
- advice: one short sentence in simple English telling the reader what to do.
- <URL> and <PHONE_NUMBER> mean a link or phone number was hidden."""


def label_train(client, workers: int = 8) -> None:
    """Label sampled real training rows with the large hosted model (cached, resumable)."""
    rows = _sample_set("train_real")
    cache = _LabelCache()
    todo = [r for r in rows if _key(r) not in cache]
    print(f"{len(rows)} real training rows; {len(rows) - len(todo)} cached, labelling {len(todo)} "
          f"with {LARGE_MODEL}")

    def label(row: dict) -> tuple[dict, str | None]:
        verdict = SOURCE_LABEL_TO_VERDICT[row["label"]]
        try:
            response = client.responses.create(
                model=LARGE_MODEL,
                instructions=TEACHER_INSTRUCTIONS.format(verdict=verdict),
                input=_prompt(row),
                temperature=0,
                max_output_tokens=300,
            )
            return row, response.output_text
        except Exception as exc:  # keep going; failures are retried on the next run
            print(f"  error: {exc}")
            return row, None

    with ThreadPoolExecutor(workers) as pool:
        for i, (row, text) in enumerate(pool.map(label, todo), 1):
            if text is not None:
                cache.put(_key(row), text)
            if i % 50 == 0:
                print(f"  {i}/{len(todo)}", flush=True)

    examples, dropped = [], 0
    for row in rows:
        label_obj = _clean_label(row, cache.get(_key(row)))
        if label_obj is None:
            dropped += 1
            continue
        examples.append(Example(_prompt(row), label_obj.to_json(), f"real:{row['source']}"))
    print(f"Dropped {dropped} rows whose labels failed checks.")
    save_examples("train_real", examples)


def _clean_label(row: dict, text: str | None) -> Prediction | None:
    """Force the human verdict and keep the label only if it meets the contract."""
    pred = parse_prediction(text or "")
    if pred is None:
        return None
    pred.verdict = SOURCE_LABEL_TO_VERDICT[row["label"]]
    if pred.verdict in ("safe", "spam"):
        pred.scam_type, pred.red_flags = "none", []
    elif pred.scam_type not in SCAM_TYPES or pred.scam_type == "none":
        pred.scam_type = "other_scam"
    pred.red_flags = pred.red_flags[:4]
    return None if contract_problems(pred) else pred


def _key(row: dict) -> str:
    return hashlib.sha1(f"{row['label']}|{row['text']}".encode()).hexdigest()


class _LabelCache:
    """Append-only JSONL cache so an interrupted labelling run never pays twice."""

    def __init__(self) -> None:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        self.path = CACHE_DIR / "teacher_labels.jsonl"
        self._data = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                item = json.loads(line)
                self._data[item["key"]] = item["text"]

    def __contains__(self, key: str) -> bool:
        return key in self._data

    def get(self, key: str) -> str | None:
        return self._data.get(key)

    def put(self, key: str, text: str) -> None:
        self._data[key] = text
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"key": key, "text": text}, ensure_ascii=False) + "\n")
