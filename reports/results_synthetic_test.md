Test set: synthetic_test (250 messages: 110 scam, 80 safe, 40 spam). ± is the 95% margin of error. Valid JSON accepts an answer missing only its final closing brace (applied to every system); the strict rate is in brackets.

| System | Balanced acc. | Scams caught | False alarms | Verdict acc. | Spam flagged | Type acc. | Valid JSON (strict) | s/msg |
|---|---|---|---|---|---|---|---|---|
| Qwen/Qwen3.5-2B (base) | **62%** | 97% ±3% | 74% ±9% | 49% ±6% | 82% ±12% | 35% | 94% (93%) | 1.29 |
| **Kavach** (2B fine-tuned) | **73%** | 96% ±4% | 51% ±11% | 65% ±6% | 32% ±14% | 39% | 98% (78%) | 1.24 |
| gemma-4-31b-it (hosted) | **86%** | 100% ±2% | 28% ±10% | 77% ±5% | 20% ±12% | 74% | 100% (100%) | 3.85 |
