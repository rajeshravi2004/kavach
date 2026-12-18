# Kavach

Kavach (कवच, "armour") is a **2B-parameter model, fine-tuned with Adaption AutoScientist,** that screens SMS and WhatsApp messages received in India and explains whether each one is a scam.
- It works with English, Hinglish, Tanglish, Hindi and Tamil.
- It is small enough to run **offline on a laptop**, so messages never leave the device.

**Try it: [kavach-seven-lemon.vercel.app](https://kavach-seven-lemon.vercel.app)**. Type or paste a message and the page tells you whether it looks like a scam, and why. The 2B model is too big for a web page, so the page uses its own very small checker (670 KB), which runs in your browser and sends your message nowhere ([web/](web/)).

| Same held-out messages | Scams warned about | Genuine messages wrongly warned about |
|---|---|---|
| Page checker, 1,000 real messages | 81%, and "not sure" on 8% | 1%, and "not sure" on 4% |
| Page checker, 250 synthetic code-mixed messages | 97%, and "not sure" on 2% | 26%, and "not sure" on 10% |

The checker is a logistic regression over words and letter groups ([web/train_checker.py](web/train_checker.py)), trained on Kavach's training set plus about 240 everyday Indian alerts and chats written for it ([web/everyday.py](web/everyday.py)). [web/site/checker.js](web/site/checker.js) then looks for warning signs it can name. Without one it does not say "scam", and when someone asks for money it says "not sure", because the words cannot show who is asking. `node web/score.mjs` measures this. Unlike Kavach, it does not name the kind of scam or write its own advice; the warning signs on the page are fixed patterns.

```
Input:  Analyze this message for scams.
        Channel: SMS
        Sender: unknown
        Message: YOUR HDFC ACCOUNT HAS BEEN BLOCKED DUE TO NON SUBMISSION OF YOUR KYC CLICK THE BELOW LINK TO UPDATE YOUR PAN NUMBER <URL>

Output: {"verdict":"scam","scam_type":"kyc_update","red_flags":["account blocked","non submission","click the below link",
         "update your pan number","unknown sender","suspicious link"],"advice":"Do not click the link and contact your bank
         through the official app."}
```
(Real output of the fine-tuned model, run locally on a 4 GB laptop GPU.)

**Headline:** on 1,000 held-out real messages, the 2B fine-tuned model matches a 31B hosted model
(89% vs 89% balanced accuracy, 10% false alarms each) while running offline on a 4 GB laptop GPU (1.1 s per message there, vs 4.1 s through the hosted API).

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
| Train | 2,487 | 1,442 | Fine-tuning: 3,929 rows, de-duplicated, no overlap with any test set |
| Validation | 400 | — | Kept aside for checks |
| Test | **1,000** (500 scam, 400 genuine, 100 spam) | 250 (110 scam, 80 safe, 40 spam, 20 suspicious) | Final scores; never trained on |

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
  - One Invent request per verdict x language "bucket" (a single request ignored the requested mix).
- **Blind label check on synthetic training rows:** `gemma-4-31b-it` re-labels each synthetic message without seeing our label; 78 of 1,520 rows where it disagreed on danger vs not were dropped. Test sets are never filtered this way, so the comparison is not biased toward the checker.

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

## Training
- **Platform:** Adaption AutoScientist, LoRA (r 16, alpha 32) on `Qwen/Qwen3.5-2B`, the smallest trainable model.
- **Run v1, AutoScientist's derived defaults** (1 epoch, learning rate 1e-5): only 21 steps, loss stuck at 2.0, and the model never learned the JSON format. Kept in `state.json` for the record.
- **Run v2, explicit settings** (2 epochs, learning rate 1e-4, batch 8): loss 2.64 -> 0.57, eval loss 0.86 -> 0.57 (no overfitting). This is the published model.
- AutoScientist's own judge scored v2 low (17% win rate) because it compares against the base model's long essays; our held-out metrics below are the real test.
- **Credits:** 180 of 1,250 used, all on Invent (synthetic data). Both training runs and all hosted-model calls together cost under 1 credit at the time of writing.

## Results
### Real messages (1,000, held out)
| System | Balanced acc. | Scams caught | False alarms | Verdict acc. | Spam flagged | Type acc. | Valid JSON (strict) | s/msg |
|---|---|---|---|---|---|---|---|---|
| Qwen/Qwen3.5-2B (base) | **66%** | 91% ±3% | 58% ±5% | 57% ±3% | 90% ±6% | n/a | 92% (91%) | 1.16 |
| **Kavach** (2B fine-tuned) | **89%** | 88% ±3% | 10% ±3% | 80% ±2% | 44% ±10% | n/a | 99% (88%) | 1.12 |
| gemma-4-31b-it (hosted) | **89%** | 89% ±3% | 10% ±3% | 78% ±3% | 28% ±9% | n/a | 100% (100%) | 4.13 |

### Synthetic Indian code-mixed messages (250, held out)
| System | Balanced acc. | Scams caught | False alarms | Verdict acc. | Spam flagged | Type acc. | Valid JSON (strict) | s/msg |
|---|---|---|---|---|---|---|---|---|
| Qwen/Qwen3.5-2B (base) | **62%** | 97% ±3% | 74% ±9% | 49% ±6% | 82% ±12% | 35% | 94% (93%) | 1.29 |
| **Kavach** (2B fine-tuned) | **73%** | 96% ±4% | 51% ±11% | 65% ±6% | 32% ±14% | 39% | 98% (78%) | 1.24 |
| gemma-4-31b-it (hosted) | **86%** | 100% ±2% | 28% ±10% | 77% ±5% | 20% ±12% | 74% | 100% (100%) | 3.85 |

- **Real messages:** fine-tuning lifts balanced accuracy from 66% to **89%**, cutting false alarms from 58% to **10%**, level with the 31B model.
- **Code-mixed messages:** 62% -> **73%**; better at catching scams than before, but false alarms (51%) are still well above the 31B model's (28%). This is the main gap left.
- **Valid JSON:** about 11% (real) and 20% (code-mixed) of fine-tuned answers stop one token early, missing only the final `}`. The evaluator accepts these for every system alike and reports the strict rate in brackets.
- Test sets mark messages with masked links and numbers (`<URL>`, `<PHONE_NUMBER>`, `<NUMBER>`), as in the source data.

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
  label_check.py   blind re-labelling of synthetic training rows; drops disagreements
  training.py      AutoScientist run (versioned hyperparameters), polling, checkpoint download
  predictors.py    base / fine-tuned (local, LoRA, batched) / hosted predictors
  evaluation.py    metrics, margins of error, results table, rescoring from saved predictions
  publish.py       Hugging Face and Kaggle release with dataset and model cards
  __main__.py      command line
notebooks/kavach_eval.ipynb Kaggle notebook: load the model, score the real test set, try a message
prompts/dataset_prompt.md   dataset specification sent to Invent
tests/                      offline unit tests (python -m unittest discover tests)
```

## Limitations
- **Few real genuine *service* SMS.** There are about 30 real bank, OTP and delivery messages per split, because people rarely publish their own bank SMS. False alarms on bank-style messages are therefore measured only roughly.
- **No public real Hinglish or Tamil scam data.** That ability is measured only on synthetic messages.
- **Some source labels are noisy.** For example, users sometimes reported real bank notices as scams.
- **Genuine OTP and bank alerts can be flagged.** For example, a real "Your OTP for SBI YONO is ..." message was marked `otp_fraud`. Few such messages exist in public data.
- **Details are looser than the verdict.** `red_flags` sometimes lists more than 4 items, and `scam_type` is right far less often than the verdict.
- **The model is an aid, not a guarantee.** A `safe` verdict does not make it safe to act on a message.

## Links
- Model: https://huggingface.co/rajehsravi332/kavach-qwen3.5-2b-lora
- Dataset: https://huggingface.co/datasets/rajehsravi332/kavach-india-scam-sms (also on Kaggle: https://www.kaggle.com/datasets/uiux18/kavach-india-scam-sms)
- Kaggle notebook: https://www.kaggle.com/code/uiux18/kavach-evaluate-scam-sms-model

## Licence
Code: Apache-2.0 ([LICENSE](LICENSE)). Data: CC BY 4.0, following its sources; please credit them.
