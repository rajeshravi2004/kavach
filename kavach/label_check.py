"""Second opinion on synthetic training labels.

The large hosted model judges each synthetic message without seeing its label.
Rows where it disagrees on the part that matters (dangerous = scam/suspicious
vs harmless = spam/safe) are dropped. Disagreements inside a side (scam vs
suspicious, spam vs safe) are kept.

Only training data is filtered. Test sets are left untouched, because filtering
them with the large model would bias the comparison in its favour.
"""
import hashlib
import json
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

from .api import hosted_call
from .config import CACHE_DIR, LARGE_MODEL
from .dataset import load_examples, save_examples
from .schema import ZERO_SHOT_INSTRUCTIONS, parse_prediction


def check(client, name: str, workers: int = 4) -> None:
    """data/<name>.jsonl -> data/<name>_checked.jsonl"""
    examples = load_examples(name)
    cache_path = CACHE_DIR / "label_check.jsonl"
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache = {}
    if cache_path.exists():
        for line in cache_path.read_text(encoding="utf-8").splitlines():
            item = json.loads(line)
            cache[item["key"]] = item["text"]

    def key(prompt: str) -> str:
        return hashlib.sha1(prompt.encode()).hexdigest()

    todo = [ex for ex in examples if key(ex.prompt) not in cache]
    print(f"{name}: {len(examples)} rows, {len(todo)} to check with {LARGE_MODEL}")

    def judge(prompt: str):
        return prompt, hosted_call(client, LARGE_MODEL, ZERO_SHOT_INSTRUCTIONS, prompt)

    with ThreadPoolExecutor(workers) as pool, cache_path.open("a", encoding="utf-8") as out:
        for i, (prompt, text) in enumerate(pool.map(judge, [ex.prompt for ex in todo]), 1):
            if text is not None:
                cache[key(prompt)] = text
                out.write(json.dumps({"key": key(prompt), "text": text}, ensure_ascii=False) + "\n")
            if i % 100 == 0:
                print(f"  {i}/{len(todo)}", flush=True)

    kept, outcome = [], Counter()
    for ex in examples:
        label, second = parse_prediction(ex.completion), parse_prediction(cache.get(key(ex.prompt), ""))
        if label is None:
            outcome["dropped: broken label"] += 1
        elif second is None:
            outcome["kept: no second opinion"] += 1
            kept.append(ex)
        elif label.flagged != second.flagged:
            outcome[f"dropped: {label.verdict} vs {second.verdict}"] += 1
        else:
            outcome["kept: agrees"] += 1
            kept.append(ex)
    for reason, count in outcome.most_common():
        print(f"  {reason}: {count}")
    save_examples(f"{name}_checked", kept)
