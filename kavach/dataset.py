"""Local data files: one JSONL per set in data/, with prompt and completion columns."""
import json
import random
import re
from collections import Counter
from dataclasses import dataclass

from .config import DATA_DIR, SEED
from .schema import PROMPT_HEADER, contract_problems, extract_message, parse_prediction


@dataclass
class Example:
    prompt: str
    completion: str
    source: str = ""


def path_of(name: str):
    return DATA_DIR / f"{name}.jsonl"


def load_examples(name: str) -> list[Example]:
    path = path_of(name)
    if not path.exists():
        raise SystemExit(f"{path} not found.")
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    # Invented datasets use enhanced_* columns; our own files use prompt/completion.
    prompt_col = "enhanced_prompt" if "enhanced_prompt" in rows[0] else "prompt"
    completion_col = "enhanced_completion" if "enhanced_completion" in rows[0] else "completion"
    return [Example(r[prompt_col] or "", r[completion_col] or "", r.get("source", name)) for r in rows]


def save_examples(name: str, examples: list[Example]) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    with path_of(name).open("w", encoding="utf-8") as f:
        for ex in examples:
            f.write(json.dumps({"prompt": ex.prompt, "completion": ex.completion, "source": ex.source},
                               ensure_ascii=False) + "\n")
    print(f"Saved {len(examples)} rows to {path_of(name)}")


def message_key(prompt: str) -> str:
    """Normalised message text, for de-duplication and leak checks."""
    return re.sub(r"\s+", " ", extract_message(prompt).lower()).strip()


def _script(text: str) -> str:
    if re.search(r"[ऀ-ॿ]", text):
        return "devanagari"
    if re.search(r"[஀-௿]", text):
        return "tamil"
    return "latin"


def audit(name: str, samples: int = 8, full_labels: bool = True) -> None:
    """Free local quality check: format, label balance, language mix, duplicates.

    full_labels=False for test sets whose gold labels hold only a verdict.
    """
    examples = load_examples(name)
    verdicts, types, scripts, sources, problems = Counter(), Counter(), Counter(), Counter(), Counter()
    bad_prompt = invalid = 0

    for ex in examples:
        bad_prompt += not ex.prompt.startswith(PROMPT_HEADER)
        scripts[_script(extract_message(ex.prompt))] += 1
        sources[ex.source] += 1
        pred = parse_prediction(ex.completion)
        if pred is None:
            invalid += 1
            continue
        verdicts[pred.verdict] += 1
        types[pred.scam_type] += 1
        if full_labels:
            problems.update(contract_problems(pred))

    n = len(examples)
    print(f"{name}: {n} rows")
    print(f"  prompt template broken : {bad_prompt}")
    print(f"  invalid JSON completion: {invalid}")
    print(f"  duplicate messages     : {n - len({message_key(e.prompt) for e in examples})}")
    print(f"  label rule problems    : {dict(problems) or 'none'}")
    print(f"  verdicts : {_pct(verdicts, n)}")
    print(f"  scripts  : {_pct(scripts, n)}")
    print(f"  sources  : {dict(sources)}")
    print(f"  types    : {dict(types.most_common())}")

    rng = random.Random(SEED)
    for ex in rng.sample(examples, min(samples, n)):
        print("-" * 72 + f"\n{ex.prompt}\n>> {ex.completion}")


def _pct(counter: Counter, n: int) -> str:
    return ", ".join(f"{k} {v / n:.0%}" for k, v in counter.most_common())
