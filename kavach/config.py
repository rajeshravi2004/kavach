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


@dataclass(frozen=True)
class SyntheticSplit:
    dataset_name: str
    rows: int


SYNTHETIC_SPLITS = {
    "synthetic_train": SyntheticSplit("kavach-synthetic-train", 1500),
    "synthetic_test": SyntheticSplit("kavach-synthetic-test", 300),
}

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
MAX_ITERATIONS = 2
TARGET_WIN_RATE = 0.75

# Large hosted model. It writes scam_type / red_flags / advice for real training
# messages (the verdict always stays the human label), and it is the "big model"
# we compare against.
LARGE_MODEL = "gemma-4-31b-it"

# ---------------------------------------------------------------- files

TRAIN_FILE = "train_combined"  # data/train_combined.jsonl, uploaded for training
TEST_SETS = ("test_real", "val_real", "synthetic_test")  # never trained on

# Bump to force new idempotency keys (i.e. deliberately pay for a fresh job).
JOB_VERSION = "v1"
