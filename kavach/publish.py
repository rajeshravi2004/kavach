"""Publish the dataset and model to Hugging Face and Kaggle.

Nothing is uploaded unless the command is run with --yes. Repos are created
private unless --public is also given, so you can review them first.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

from .config import BASE_MODEL, DATA_DIR, REPORTS_DIR, ROOT, TEST_SETS, TRAIN_FILE

HF_USER = "rajehsravi332"
HF_DATASET_REPO = f"{HF_USER}/kavach-india-scam-sms"
HF_MODEL_REPO = f"{HF_USER}/kavach-qwen3.5-2b-lora"
KAGGLE_USER = "uiux18"
KAGGLE_DATASET_SLUG = "kavach-india-scam-sms"
KAGGLE_NOTEBOOK_SLUG = "kavach-evaluate-scam-sms-model"
GITHUB_URL = "https://github.com/rajeshravi2004/kavach"

DATA_FILES = [TRAIN_FILE, *TEST_SETS]
STAGING = ROOT / "build" / "publish"

SOURCES = """Real messages come from [rasheq/scam-shield-sms](https://huggingface.co/datasets/rasheq/scam-shield-sms) (CC BY 4.0). That dataset gathers:
- Agarwal, Papasavva, Suarez-Tangil, Vasek. *Fishing for Smishing: Understanding SMS Phishing Infrastructure and Strategies by Mining Public User Reports.* ACM IMC 2025.
- Mishra, Soni. *SMS Phishing Dataset for Machine Learning and Pattern Recognition.* Mendeley Data, 2022. doi:10.17632/f45bkkt8pr.1
- Nahapetyan et al. *On SMS Phishing Tactics and Infrastructure.* IEEE S&P 2024.

Synthetic Indian code-mixed messages were generated with Adaption Invent a Dataset."""


def _results_markdown() -> str:
    parts = [p.read_text(encoding="utf-8") for p in sorted(REPORTS_DIR.glob("results_*.md"))]
    return "\n\n".join(parts) if parts else "_Results pending._"


def _stage_data() -> Path:
    target = STAGING / "data"
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    for name in DATA_FILES:
        shutil.copy(DATA_DIR / f"{name}.jsonl", target / f"{name}.jsonl")
    return target


def _dataset_card() -> str:
    return f"""---
license: cc-by-4.0
language: [en, hi, ta]
task_categories: [text-classification, text-generation]
tags: [scam-detection, smishing, india, hinglish, tanglish, adaption]
pretty_name: Kavach India Scam SMS
---
# Kavach India Scam SMS

Training and evaluation data for [Kavach]({GITHUB_URL}), a small offline model that flags scam SMS and WhatsApp messages in India.

| File | Rows | Content |
|---|---|---|
| `{TRAIN_FILE}.jsonl` | 3,929 | 2,487 real human-labelled SMS plus 1,442 synthetic Indian code-mixed messages, de-duplicated, with no message shared with any test file |
| `test_real.jsonl` | 1,000 | Held-out real SMS: 500 scam, 400 genuine, 100 spam. Only the human verdict is given. |
| `val_real.jsonl` | 400 | Held-out real SMS for validation |
| `synthetic_test.jsonl` | 250 | Held-out synthetic messages in English, Hinglish, Tanglish, Hindi and Tamil |

Each row has `prompt` (a fixed template around the message), `completion` (JSON: `verdict`, `scam_type`, `red_flags`, `advice`) and `source`.
- Verdicts on real messages are the original human labels.
- For real training rows, `gemma-4-31b-it` filled in only `scam_type`, `red_flags` and `advice`.

## Sources and licence
{SOURCES}

Each part keeps its source's licence (CC BY 4.0). Please credit the original authors.
"""


def _model_card() -> str:
    return f"""---
base_model: {BASE_MODEL}
library_name: peft
license: apache-2.0
language: [en, hi, ta]
tags: [lora, scam-detection, smishing, india, adaption, autoscientist]
datasets: [{HF_DATASET_REPO}]
---
# Kavach: Qwen3.5-2B LoRA for scam-SMS detection in India

A LoRA adapter for `{BASE_MODEL}`, trained with **Adaption AutoScientist**.
- **What it does:** reads one SMS or WhatsApp message and returns JSON with a verdict (`scam`, `suspicious`, `spam` or `safe`), the scam type, up to four warning signs and one line of advice.
- **Languages:** English, Hinglish, Tanglish, Hindi and Tamil.
- **Runs offline:** it fits on a 4 GB laptop GPU in 4-bit.

Code, method and limitations: {GITHUB_URL}

## Prompt format
```
Analyze this message for scams.
Channel: SMS
Sender: unknown
Message: <message text>
```

## Usage
The adapter was trained on the full image+text Qwen3.5 class, so load that class
(the text-only class leaves the adapter unapplied, with only a warning):

```python
from transformers import AutoModelForImageTextToText, AutoTokenizer
from peft import PeftModel

tokenizer = AutoTokenizer.from_pretrained("{BASE_MODEL}")
base = AutoModelForImageTextToText.from_pretrained("{BASE_MODEL}", torch_dtype="auto", device_map="auto")
model = PeftModel.from_pretrained(base, "{HF_MODEL_REPO}")
prompt = "Analyze this message for scams.\\nChannel: SMS\\nSender: unknown\\nMessage: Your KYC is expired, update now <URL>"
text = tokenizer.apply_chat_template([{{"role": "user", "content": prompt}}], tokenize=False,
                                     add_generation_prompt=True, enable_thinking=False)
inputs = tokenizer(text, return_tensors="pt").to(model.device)
out = model.generate(**inputs, max_new_tokens=160, do_sample=False)
print(tokenizer.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True))
```

## Results
{_results_markdown()}

## Training data
[{HF_DATASET_REPO}](https://huggingface.co/datasets/{HF_DATASET_REPO})

{SOURCES}

## Limitations
- There are few real genuine *service* SMS (bank alerts, OTPs), so false alarms on them are measured only roughly.
- Hinglish and Tamil are evaluated on synthetic messages only.
- The model is an aid, not a guarantee.
"""


# ---------------------------------------------------------------- Hugging Face

def hugging_face(public: bool) -> None:
    from huggingface_hub import HfApi

    from .training import find_adapter_dir

    api = HfApi()
    private = not public

    api.create_repo(HF_DATASET_REPO, repo_type="dataset", private=private, exist_ok=True)
    data_dir = _stage_data()
    (data_dir / "README.md").write_text(_dataset_card(), encoding="utf-8")
    api.upload_folder(repo_id=HF_DATASET_REPO, repo_type="dataset", folder_path=data_dir,
                      commit_message="Kavach dataset")
    print(f"Dataset: https://huggingface.co/datasets/{HF_DATASET_REPO}")

    api.create_repo(HF_MODEL_REPO, repo_type="model", private=private, exist_ok=True)
    model_dir = STAGING / "model"
    shutil.rmtree(model_dir, ignore_errors=True)
    shutil.copytree(find_adapter_dir(), model_dir)
    (model_dir / "README.md").write_text(_model_card(), encoding="utf-8")
    api.upload_folder(repo_id=HF_MODEL_REPO, repo_type="model", folder_path=model_dir,
                      commit_message="Kavach LoRA adapter")
    print(f"Model:   https://huggingface.co/{HF_MODEL_REPO}")


# ---------------------------------------------------------------- Kaggle

def _kaggle(*args: str) -> None:
    env = dict(os.environ)
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if line.startswith("KAGGLE_API_TOKEN="):
            env["KAGGLE_API_TOKEN"] = line.split("=", 1)[1].strip()
    exe = ROOT / ".venv" / "Scripts" / "kaggle.exe"
    subprocess.run([str(exe), *args], check=True, env=env)


def kaggle_dataset(public: bool) -> None:
    folder = _stage_data()
    (folder / "README.md").write_text(_dataset_card().split("---", 2)[2], encoding="utf-8")
    meta = {
        "title": "Kavach India Scam SMS",
        "id": f"{KAGGLE_USER}/{KAGGLE_DATASET_SLUG}",
        "licenses": [{"name": "CC-BY-4.0"}],
        "subtitle": "Real + Indian code-mixed scam SMS for training small offline detectors",
    }
    (folder / "dataset-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    args = ["datasets", "create", "-p", str(folder), "-r", "zip"]
    if public:
        args.append("--public")
    _kaggle(*args)
    print(f"Kaggle dataset: https://www.kaggle.com/datasets/{KAGGLE_USER}/{KAGGLE_DATASET_SLUG}")


def kaggle_notebook(public: bool) -> None:
    """Push notebooks/kavach_eval.ipynb; Kaggle runs it on a GPU and shows the output."""
    folder = STAGING / "notebook"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    shutil.copy(ROOT / "notebooks" / "kavach_eval.ipynb", folder / "kavach_eval.ipynb")
    meta = {
        "id": f"{KAGGLE_USER}/{KAGGLE_NOTEBOOK_SLUG}",
        "title": "Kavach: evaluate scam-SMS model",
        "code_file": "kavach_eval.ipynb",
        "language": "python",
        "kernel_type": "notebook",
        "is_private": not public,
        "enable_gpu": True,
        "enable_internet": True,
        "dataset_sources": [f"{KAGGLE_USER}/{KAGGLE_DATASET_SLUG}"],
        "competition_sources": [],
        "kernel_sources": [],
    }
    (folder / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    _kaggle("kernels", "push", "-p", str(folder))
    print(f"Kaggle notebook: https://www.kaggle.com/code/{KAGGLE_USER}/{KAGGLE_NOTEBOOK_SLUG}")
