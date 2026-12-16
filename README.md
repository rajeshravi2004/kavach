# Kavach

Kavach (कवच, "armour") is a **2B-parameter model, fine-tuned with Adaption AutoScientist,** that screens SMS and WhatsApp messages received in India and explains whether each one is a scam.
- It works with English, Hinglish, Tanglish, Hindi and Tamil.
- It is small enough to run **offline on a laptop**, so messages never leave the device.

```
Input:  Analyze this message for scams.
        Channel: SMS
        Sender: unknown
        Message: YOUR HDFC ACCOUNT HAS BEEN BLOCKED DUE TO NON SUBMISSION OF YOUR KYC CLICK THE BELOW LINK TO UPDATE YOUR PAN NUMBER <URL>

Output: {"verdict":"scam","scam_type":"kyc_update","red_flags":["threat of account block","unofficial link","asks for pan details"],
         "advice":"Do not click the link; banks never ask for KYC or PAN updates by SMS link."}
```

## Why
- **The problem:** UPI, KYC, "digital arrest" and fake-job scams are among the most common frauds in India. Many arrive in code-mixed text such as Hinglish or Tanglish.
- **Large models** catch them, but they run in the cloud. That means sending people's private messages to a server, and paying for every message.
- **Small models** can run on a phone or laptop. Out of the box, though, they raise false alarms on genuine bank or OTP messages, miss code-mixed scams, and don't follow a strict output format.
- **Goal:** a small model that gets close to a large one on this task.

## Output contract
| Field | Values |
|---|---|
| `verdict` | `scam` (tries to steal money, data or access), `suspicious`, `spam` (unwanted but genuine promotion), `safe` |
| `scam_type` | `kyc_update`, `otp_fraud`, `upi_collect_request`, `fake_job_task`, `lottery_prize`, `electricity_bill`, `courier_customs`, `digital_arrest`, `investment_trading`, `loan_app`, `fake_customer_care`, `refund_cashback`, `impersonation_family`, `other_scam`, `none` |
| `red_flags` | Up to 4 warning signs found in the message |
| `advice` | One sentence on what to do |

## Data
| Set | Real messages | Synthetic Indian code-mixed messages | Use |
|---|---|---|---|
| Train | 2,500 | 1,500 | Fine-tuning (merged, de-duplicated, checked against test sets for overlap) |
| Validation | 400 | — | Checks before the final test |
| Test | **1,000** (500 scam, 400 genuine, 100 spam) | 300 | Final scores; never trained on |

- **Real messages** come from [`rasheq/scam-shield-sms`](https://huggingface.co/datasets/rasheq/scam-shield-sms) (CC BY 4.0), which collects:
  - **IMC 2025 public smishing reports:** Agarwal et al., *Fishing for Smishing*, ACM IMC 2025.
  - **The Mishra & Soni SMS phishing dataset:** Mendeley Data 2022, doi 10.17632/f45bkkt8pr.1.
  - **The NCSU smishing releases:** Nahapetyan et al., IEEE S&P 2024.
- That dataset keeps messages that share a template inside the same split. So our real training rows come only from its train split, our validation rows from its val split, and our test rows from its test split.
- **Verdicts are always the human labels.** For real training rows, a large hosted model (`gemma-4-31b-it`) only fills in `scam_type`, `red_flags` and `advice`.
- **Synthetic messages** come from Adaption **Invent a Dataset**, driven by [prompts/dataset_prompt.md](prompts/dataset_prompt.md):
  - 14 scam types.
  - English, Hinglish, Tanglish, Hindi and Tamil.
  - Realistic Indian SMS sender IDs.
  - At least 25% hard cases.

## Evaluation
All three systems answer the same held-out test messages:
- **Base** Qwen3.5-2B, told the output format.
- **Fine-tuned** Kavach.
- **Large hosted model** `gemma-4-31b-it`, told the output format.

| Metric | Meaning |
|---|---|
| **Balanced accuracy** (headline) | Average of *scams caught* and *1 − false alarms* |
| Scams caught | Real scams flagged as `scam` or `suspicious` |
| False alarms | Genuine messages wrongly flagged |
| Spam flagged | Promotions wrongly flagged as dangerous |
| Verdict accuracy, type accuracy, valid JSON, seconds per message | |

Every rate is reported with its 95% margin of error (Wilson interval).

## Results
_Filled in after training._

## Run it
```bash
python -m venv .venv && .venv\Scripts\activate
pip install -r requirements.txt            # platform steps
pip install -r requirements-local.txt      # local models (install PyTorch with CUDA first)
copy .env.example .env                     # add ADAPTION_API_KEY

python -m kavach --help                    # every step, in order, with its credit cost
```
Steps that spend credits refuse to run without `--yes`. Every paid job uses an idempotency key and is recorded in `state.json`, so running a step again resumes the existing job and never pays twice.

## Code layout
```
kavach/
  config.py        all settings: set sizes, models, paths
  schema.py        input template and JSON output contract (shared by data, eval and demo)
  api.py           Adaption client, job-state file, dataset polling
  dataset.py       local JSONL files, de-duplication keys, audit report
  synthetic.py     Adaption Invent: estimate, generate, download
  real_data.py     real SMS: held-out test/validation sets, labelled training rows
  training_set.py  merge + de-duplicate + leak check, upload for training
  training.py      AutoScientist run, polling, checkpoint download
  predictors.py    base / fine-tuned (local, LoRA, batched) / hosted predictors
  evaluation.py    metrics, margins of error, results table
  __main__.py      command line
prompts/dataset_prompt.md   dataset specification sent to Invent
tests/                      offline unit tests (python -m unittest discover tests)
```

## Limitations
- **Few real genuine *service* SMS.** There are about 30 real bank, OTP and delivery messages per split, because people rarely publish their own bank SMS. False alarms on bank-style messages are therefore measured only roughly.
- **No public real Hinglish or Tamil scam data.** That ability is measured only on synthetic messages.
- **Some source labels are noisy.** For example, users sometimes reported real bank notices as scams.
- **The model is an aid, not a guarantee.** A `safe` verdict does not make it safe to act on a message.
