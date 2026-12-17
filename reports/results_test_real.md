Test set: test_real (1000 messages: 500 scam, 400 safe, 100 spam). ± is the 95% margin of error. Valid JSON accepts an answer missing only its final closing brace (applied to every system); the strict rate is in brackets.

| System | Balanced acc. | Scams caught | False alarms | Verdict acc. | Spam flagged | Type acc. | Valid JSON (strict) | s/msg |
|---|---|---|---|---|---|---|---|---|
| Qwen/Qwen3.5-2B (base) | **66%** | 91% ±3% | 58% ±5% | 57% ±3% | 90% ±6% | n/a | 92% (91%) | 1.16 |
| **Kavach** (2B fine-tuned) | **89%** | 88% ±3% | 10% ±3% | 80% ±2% | 44% ±10% | n/a | 99% (88%) | 1.12 |
| gemma-4-31b-it (hosted) | **89%** | 89% ±3% | 10% ±3% | 78% ±3% | 28% ±9% | n/a | 100% (100%) | 4.13 |
