"""Score systems on a test set and write a results table."""
import json
import math
import time
from dataclasses import asdict, dataclass

from .config import BASE_MODEL, LARGE_MODEL, REPORTS_DIR
from .dataset import load_examples
from .predictors import make_predictor
from .schema import parse_prediction

CHUNK = 32  # messages per predictor call (progress is printed per chunk)


@dataclass
class Scores:
    system: str
    test_set: str
    n: int
    valid_json: float         # output follows the JSON contract (missing final brace repaired)
    strict_json: float        # same, with no repair at all
    verdict_accuracy: float   # exact scam / suspicious / spam / safe match
    scam_caught: float        # true scams flagged as scam or suspicious (recall)
    false_alarms: float       # genuine (safe) messages wrongly flagged
    balanced_accuracy: float  # mean of scam_caught and (1 - false_alarms): the headline number
    spam_flagged: float       # promotional spam flagged as dangerous (lower is better)
    type_accuracy: float | None  # scam_type match, only where the gold label has a type
    seconds_per_msg: float
    counts: dict  # raw hit/total counts, for margins of error


def evaluate(systems: list[str], test_set: str, client=None, limit: int | None = None) -> list[Scores]:
    examples = load_examples(test_set)[:limit]
    REPORTS_DIR.mkdir(exist_ok=True)
    results = []
    for system in systems:
        print(f"\n=== {system} on {test_set} ({len(examples)} rows) ===")
        predict = make_predictor(system, client)
        results.append(_score(system, test_set, predict, examples))
    report(test_set)
    return results


SYSTEM_ORDER = ("base", "finetuned", "hosted")
SYSTEM_LABELS = {
    "base": f"{BASE_MODEL} (base)",
    "finetuned": "**Kavach** (2B fine-tuned)",
    "hosted": f"{LARGE_MODEL} (hosted)",
}


def report(test_set: str) -> None:
    """Combined table from every saved scores file for this test set (runs may be separate)."""
    results = []
    for system in SYSTEM_ORDER:
        path = REPORTS_DIR / f"scores_{test_set}_{system}.json"
        if path.exists():
            saved = json.loads(path.read_text(encoding="utf-8"))
            saved.setdefault("strict_json", saved["valid_json"])
            results.append(Scores(**saved))
    if not results:
        raise SystemExit(f"No scores saved for {test_set} yet.")
    _write_table(results, test_set)


def _rate(hits: int, total: int) -> float:
    return hits / total if total else 0.0


def _score(system: str, test_set: str, predict, examples) -> Scores:
    start_time = time.perf_counter()
    log_path = REPORTS_DIR / f"predictions_{test_set}_{system}.jsonl"
    rows = []
    with log_path.open("w", encoding="utf-8") as log:
        for start in range(0, len(examples), CHUNK):
            chunk = examples[start:start + CHUNK]
            for ex, raw in zip(chunk, predict([ex.prompt for ex in chunk])):
                row = {"prompt": ex.prompt, "gold": ex.completion, "output": raw}
                log.write(json.dumps(row, ensure_ascii=False) + "\n")
                rows.append(row)
            done = start + len(chunk)
            print(f"  {done}/{len(examples)}  ({(time.perf_counter() - start_time) / done:.2f} s/msg)", flush=True)
    seconds = (time.perf_counter() - start_time) / len(examples)
    return _save_scores(system, test_set, rows, seconds)


def rescore(test_set: str) -> None:
    """Recompute every system's scores from its saved predictions (no model runs).
    Use after a change to parsing or metrics; timing is kept from the original run."""
    for system in SYSTEM_ORDER:
        log_path = REPORTS_DIR / f"predictions_{test_set}_{system}.jsonl"
        scores_path = REPORTS_DIR / f"scores_{test_set}_{system}.json"
        if not (log_path.exists() and scores_path.exists()):
            continue
        rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
        seconds = json.loads(scores_path.read_text(encoding="utf-8"))["seconds_per_msg"]
        _save_scores(system, test_set, rows, seconds)
    report(test_set)


def _save_scores(system: str, test_set: str, rows: list[dict], seconds: float) -> Scores:
    counts = dict(valid=0, strict=0, correct=0, scams=0, caught=0, safes=0, alarms=0, spams=0,
                  spam_flagged=0, typed=0, type_hits=0)
    for row in rows:
        gold = parse_prediction(row["gold"])
        counts["strict"] += parse_prediction(row["output"]) is not None
        _count(counts, gold, parse_prediction(row["output"], repair=True))

    n = len(rows)
    caught = _rate(counts["caught"], counts["scams"])
    alarms = _rate(counts["alarms"], counts["safes"])
    scores = Scores(
        system=system,
        test_set=test_set,
        n=n,
        valid_json=_rate(counts["valid"], n),
        strict_json=_rate(counts["strict"], n),
        verdict_accuracy=_rate(counts["correct"], n),
        scam_caught=caught,
        false_alarms=alarms,
        balanced_accuracy=(caught + 1 - alarms) / 2,
        spam_flagged=_rate(counts["spam_flagged"], counts["spams"]),
        type_accuracy=_rate(counts["type_hits"], counts["typed"]) if counts["typed"] else None,
        seconds_per_msg=seconds,
        counts=counts,
    )
    (REPORTS_DIR / f"scores_{test_set}_{system}.json").write_text(json.dumps(asdict(scores), indent=2))
    print(f"{system}: balanced accuracy {scores.balanced_accuracy:.1%}")
    return scores


def _count(c: dict, gold, pred) -> None:
    flagged = bool(pred and pred.flagged)
    if pred:
        c["valid"] += 1
        c["correct"] += pred.verdict == gold.verdict
    if gold.verdict == "scam":
        c["scams"] += 1
        c["caught"] += flagged
        if gold.scam_type not in ("", "none"):
            c["typed"] += 1
            c["type_hits"] += bool(pred and pred.scam_type == gold.scam_type)
    elif gold.verdict == "safe":
        c["safes"] += 1
        c["alarms"] += flagged
    elif gold.verdict == "spam":
        c["spams"] += 1
        c["spam_flagged"] += flagged


def margin(hits: int, total: int, z: float = 1.96) -> float:
    """Half-width of the 95% Wilson score interval, as a proportion."""
    if not total:
        return 0.0
    p = hits / total
    return z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / (1 + z * z / total)


def _write_table(results: list[Scores], test_set: str) -> None:
    def pct(x):
        return "n/a" if x is None else f"{x:.0%}"

    def with_margin(x, hits, total):
        return f"{x:.0%} ±{margin(hits, total):.0%}" if total else "n/a"

    c0 = results[0].counts
    lines = [
        f"Test set: {test_set} ({results[0].n} messages: {c0['scams']} scam, {c0['safes']} safe, "
        f"{c0['spams']} spam). ± is the 95% margin of error. Valid JSON accepts an answer missing "
        "only its final closing brace (applied to every system); the strict rate is in brackets.",
        "",
        "| System | Balanced acc. | Scams caught | False alarms | Verdict acc. | Spam flagged | Type acc. | Valid JSON (strict) | s/msg |",
        "|" + "---|" * 9,
    ]
    for s in results:
        c = s.counts
        lines.append(
            f"| {SYSTEM_LABELS[s.system]} | **{pct(s.balanced_accuracy)}** "
            f"| {with_margin(s.scam_caught, c['caught'], c['scams'])} "
            f"| {with_margin(s.false_alarms, c['alarms'], c['safes'])} "
            f"| {with_margin(s.verdict_accuracy, c['correct'], s.n)} "
            f"| {with_margin(s.spam_flagged, c['spam_flagged'], c['spams'])} "
            f"| {pct(s.type_accuracy)} | {pct(s.valid_json)} ({pct(s.strict_json)}) | {s.seconds_per_msg:.2f} |"
        )
    path = REPORTS_DIR / f"results_{test_set}.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lines) + f"\n\nSaved {path}")
