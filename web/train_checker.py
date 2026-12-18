"""Train the website's checker: a tiny model that reads a typed message inside the page.

    pip install scikit-learn
    python web/train_checker.py          # writes web/site/checker.json and prints its test scores

It is not Kavach itself (2 billion parameters, too big for a web page). It is a logistic
regression over words and letter groups, trained on the same messages, small enough to
download in a moment. web/site/checker.js does the same sums in the browser.
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.linear_model import LogisticRegression

from everyday import rows

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / "data", ROOT / "web" / "site" / "checker.json"
CLASSES = ("scam", "spam", "safe")  # "suspicious" counts as scam: both mean "do not trust it"
FEATURES, MIN_COUNT, STRENGTH = 24000, 2, 12.0

URL = re.compile(r"<url>|https?\s*:?\s*/*\s*\S*|www\.\S+|\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|in|org|net|info|xyz|top|co|ly|me|site|online|link|shop|club|app|io|cc|live|gd|id)\b(?:/\S*)?", re.I | re.A)
PHONE = re.compile(r"<phone_number>|\+?\d[\d\s-]{8,}\d", re.A)
NUMBER = re.compile(r"<[a-z_]+>|[\d०-९௦-௯][\d०-९௦-௯,.]*", re.A)
# Letters, with the vowel signs of Indian scripts kept inside the word.
WORD = re.compile(r"[^\W\d_](?:[^\W\d_]|[ऀ-෿])*")


def words(message: str) -> list[str]:
    text = message.lower()
    text = URL.sub(" zurl ", text)
    text = PHONE.sub(" zphone ", text)
    text = NUMBER.sub(" znum ", text)
    return WORD.findall(text)


def features(message: str) -> list[str]:
    ws = words(message)
    found = ["w:" + w for w in ws] + [f"b:{a} {b}" for a, b in zip(ws, ws[1:])]
    for w in ws:
        if w in ("zurl", "zphone", "znum"):
            continue
        padded = f" {w} "
        found += ["c:" + padded[i:i + n] for n in (3, 4, 5) for i in range(len(padded) - n + 1)]
    return found


def load(name: str) -> list[tuple[str, str, str]]:
    rows = []
    for line in (DATA / f"{name}.jsonl").read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        verdict = json.loads(row["completion"])["verdict"]
        rows.append((row["prompt"].split("\nMessage: ", 1)[1], "scam" if verdict == "suspicious" else verdict, row["source"]))
    return rows


def matrix(messages, index, idf):
    data, cols, ptr = [], [], [0]
    for message in messages:
        counts = Counter(f for f in features(message) if f in index)
        row = {index[f]: (1 + math.log(n)) * idf[index[f]] for f, n in counts.items()}
        norm = math.sqrt(sum(v * v for v in row.values())) or 1.0
        cols += row.keys(); data += [v / norm for v in row.values()]; ptr.append(len(cols))
    return csr_matrix((data, cols, ptr), shape=(len(messages), len(index)))


def report(name, rows, p_scam):
    danger = np.array([y == "scam" for _, y, _ in rows]); safe = np.array([y == "safe" for _, y, _ in rows]); spam = np.array([y == "spam" for _, y, _ in rows])
    for cut in (0.45, 0.65):
        flag = p_scam >= cut
        print(f"{name:15} cut {cut}: scams caught {flag[danger].mean():.0%}, genuine flagged {flag[safe].mean():.0%}, adverts flagged {flag[spam].mean():.0%}")


def main() -> None:
    train = load("train_combined") + rows()
    print(len(train), Counter(y for _, y, _ in train))
    seen = Counter(f for m, _, _ in train for f in set(features(m)))
    vocab = [f for f, n in seen.items() if n >= MIN_COUNT]
    index = {f: i for i, f in enumerate(vocab)}
    idf = np.array([math.log((1 + len(train)) / (1 + seen[f])) + 1 for f in vocab])
    y = np.array([CLASSES.index(v) for _, v, _ in train])
    fit = lambda x: LogisticRegression(alpha=1 / STRENGTH, max_iter=2000, class_weight="balanced").fit(x, y)
    first = fit(matrix([m for m, _, _ in train], index, idf))
    # Keep only the features that matter most, then fit again: a small file for phones.
    keep = np.argsort(-np.abs(first.coef_).max(0) * idf)[:FEATURES]
    vocab = [vocab[i] for i in sorted(keep)]
    index = {f: i for i, f in enumerate(vocab)}
    idf = np.array([math.log((1 + len(train)) / (1 + seen[f])) + 1 for f in vocab])
    model = fit(matrix([m for m, _, _ in train], index, idf))
    weights = np.round(model.coef_ * idf * 20).astype(int)  # whole numbers keep the file small
    squares = np.round(idf, 2)
    for name in ("val_real", "test_real", "synthetic_test"):
        held_out = load(name)
        report(name, held_out, model.predict_proba(matrix([m for m, _, _ in held_out], index, idf))[:, 0])
    OUT.write_text(json.dumps({"classes": CLASSES, "bias": [round(float(b), 3) for b in model.intercept_], "scale": 20,
                               "features": vocab, "idf": squares.tolist(), "weights": weights.T.tolist()},
                              ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(OUT.stat().st_size // 1024, "KB,", len(vocab), "features")
    if "--try" in sys.argv:
        tries = json.loads((ROOT / "web" / "tries.json").read_text(encoding="utf-8"))
        p = model.predict_proba(matrix([t["message"] for t in tries], index, idf))
        (ROOT / "web" / "tries.expected.json").write_text(json.dumps([round(float(q[0]), 3) for q in p]), encoding="utf-8")
        for t, q in zip(tries, p):
            print("ok " if (q[0] >= .5) == (t["truth"] == "scam") else "BAD", np.round(q, 2), t["truth"], t["message"][:90])


if __name__ == "__main__":
    main()
