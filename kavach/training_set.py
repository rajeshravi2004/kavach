"""Merge synthetic and real training rows into one file and upload it for training."""
import random

from .api import State, to_json, wait_for_dataset
from .config import JOB_VERSION, SEED, SYNTHETIC_EXTRA, TEST_SETS, TRAIN_FILE
from .dataset import load_examples, message_key, path_of, save_examples

TRAIN_PARTS = ("synthetic_train_checked", f"{SYNTHETIC_EXTRA}_checked", "train_real")


def build() -> None:
    """Label-checked synthetic rows + real rows -> data/train_combined (free).

    Drops duplicates and any message that also appears in a test set.
    """
    test_keys = set()
    for name in TEST_SETS:
        if path_of(name).exists():
            test_keys |= {message_key(e.prompt) for e in load_examples(name)}
        else:
            print(f"  warning: {name} not built yet, so leak check against it is skipped")

    merged, seen, leaks, dupes = [], set(), 0, 0
    for name in TRAIN_PARTS:
        for ex in load_examples(name):
            key = message_key(ex.prompt)
            if key in test_keys:
                leaks += 1
            elif key in seen:
                dupes += 1
            else:
                seen.add(key)
                merged.append(ex)

    random.Random(SEED).shuffle(merged)
    print(f"Removed {leaks} rows that appear in a test set and {dupes} duplicates.")
    save_examples(TRAIN_FILE, merged)
    if len(merged) < 1000:
        raise SystemExit(f"Only {len(merged)} rows: AutoScientist needs at least 1,000.")


def upload(client, state: State) -> None:
    """Upload data/train_combined.jsonl as a ready-to-train (raw) dataset."""
    key = "dataset.train_combined"
    dataset_id = state.get(key).get("id")
    if dataset_id:
        print(f"Already uploaded as {dataset_id}.")
    else:
        response = client.datasets.upload_file(
            path_of(TRAIN_FILE),
            name=f"kavach-train-{JOB_VERSION}",
            processing_mode="raw",
            column_mapping={"prompt": "prompt", "completion": "completion"},
        )
        print(to_json(response))
        dataset_id = response.dataset_id
        state.update(key, id=dataset_id)

    record = wait_for_dataset(client, dataset_id)
    state.update(key, status=record.status, rows=record.row_count)
    print(f"Training dataset {dataset_id}: {record.row_count} rows, ready.")
