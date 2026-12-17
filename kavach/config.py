"""Every tunable setting in one place."""
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
CACHE_DIR = DATA_DIR / "cache"
MODEL_DIR = ROOT / "model"
REPORTS_DIR = ROOT / "reports"
STATE_FILE = ROOT / "state.json"
DATASET_PROMPT_FILE = ROOT / "prompts" / "dataset_prompt.md"
SEED = 42

# ---------------------------------------------------------------- synthetic data (Adaption Invent)
# One long prompt asking for a percentage mix does not work: Invent returned 90%
# English and 77% scams. So each Invent request asks for ONE verdict in ONE
# language ("bucket"), which gives exact control at the same price per row.


@dataclass(frozen=True)
class Bucket:
    split: str      # "synthetic_train" or "synthetic_test"
    verdict: str    # scam | suspicious | spam | safe
    language: str   # key of LANGUAGES in synthetic.py
    rows: int

    @property
    def name(self) -> str:
        return f"{self.split}-{self.verdict}-{self.language}"


def _buckets(split: str, plan: dict[str, dict[str, int]]) -> list[Bucket]:
    return [Bucket(split, verdict, language, rows)
            for verdict, by_language in plan.items() for language, rows in by_language.items()]


SYNTHETIC_BUCKETS = _buckets("synthetic_train", {   # 1,220 rows
    "scam":       {"english": 130, "hinglish": 170, "tanglish": 110, "hindi": 50, "tamil": 30},
    "safe":       {"english": 110, "hinglish": 110, "tanglish": 70, "hindi": 40, "tamil": 30},
    "suspicious": {"english": 50, "hinglish": 50, "tanglish": 30, "hindi": 20},
    "spam":       {"english": 60, "hinglish": 80, "tanglish": 50, "hindi": 30},
}) + _buckets("synthetic_test", {                    # 250 rows, code-mixed and Indic scripts only
    "scam":       {"hinglish": 50, "tanglish": 35, "hindi": 15, "tamil": 10},
    "safe":       {"hinglish": 35, "tanglish": 25, "hindi": 10, "tamil": 10},
    "suspicious": {"hinglish": 10, "tanglish": 10},
    "spam":       {"hinglish": 20, "tanglish": 15, "hindi": 5},
})

# A first single-prompt test set (300 rows, mostly English). Kept as extra
# English training data rather than wasted.
SYNTHETIC_EXTRA = "synthetic_extra"

# ---------------------------------------------------------------- real data
# Real, human-labelled messages from rasheq/scam-shield-sms (CC BY 4.0), which
# collects IMC 2025 public smishing reports, Mishra & Soni (Mendeley 2022) and
# NCSU smishing releases. Its train and test splits share no message templates,
# so real train rows come only from its train split and real test rows only
# from its test split (validation likewise from its val split).
REAL_SOURCE_DIR = RAW_DIR / "scam_shield_sms"
REAL_SOURCE_URL = "https://huggingface.co/datasets/rasheq/scam-shield-sms/resolve/main/{split}.csv"

# How many real SMS to draw per group, per set: {set name: (source split, plan)}.
# Test sizes target ~400+ per main class so a 95% margin of error is about +-3-5 points.
# Groups with fewer rows than asked (e.g. safe_service) contribute everything they have.
REAL_SETS = {
    "test_real": ("test", {"scam_india": 284, "scam_other": 216, "safe_service": 30,
                           "safe_personal": 370, "spam": 100}),
    "val_real": ("val", {"scam_india": 100, "scam_other": 100, "safe_service": 30,
                         "safe_personal": 120, "spam": 50}),
    "train_real": ("train", {"scam_india": 800, "scam_other": 600, "safe_service": 237,
                             "safe_personal": 563, "spam": 300}),
}

# ---------------------------------------------------------------- models

# Smallest model in the live `autoscientist.list_models()` list (checked 2026-12-16):
# cheapest to train and small enough to run offline on a laptop GPU in 4-bit.
BASE_MODEL = "Qwen/Qwen3.5-2B"
MAX_ITERATIONS = 1  # we set the hyperparameters ourselves, so one iteration is enough
TARGET_WIN_RATE = 0.75

# Training runs, by version. v1 used AutoScientist's derived defaults (1 epoch at
# learning rate 1e-5): 21 steps, loss still falling at 2.0, and the adapter did not
# learn the JSON format. v2 uses standard LoRA settings for a ~4k-row SFT set.
RUN_VERSION = "v2"
TRAIN_HYPERPARAMS = {
    "v1": None,  # AutoScientist defaults
    # Max batch size for Qwen3.5-2B LoRA is 8 (API limit): ~490 steps per epoch.
    "v2": {"n_epochs": 2, "learning_rate": 1e-4, "batch_size": 8, "lora_r": 16, "lora_alpha": 32},
}

# Large hosted model. It writes scam_type / red_flags / advice for real training
# messages (the verdict always stays the human label), and it is the "big model"
# we compare against.
LARGE_MODEL = "gemma-4-31b-it"

# ---------------------------------------------------------------- files

TRAIN_FILE = "train_combined"  # data/train_combined.jsonl, uploaded for training
TEST_SETS = ("test_real", "val_real", "synthetic_test")  # never trained on

# Bump to force new idempotency keys (i.e. deliberately pay for a fresh job).
JOB_VERSION = "v1"
