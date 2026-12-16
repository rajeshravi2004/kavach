"""Synthetic Indian code-mixed data from Adaption Invent."""
from .api import State, confirm_spend, to_json, wait_for_dataset
from .config import DATA_DIR, DATASET_PROMPT_FILE, JOB_VERSION, SYNTHETIC_SPLITS
from .dataset import load_examples, save_examples


def dataset_prompt() -> str:
    text = DATASET_PROMPT_FILE.read_text(encoding="utf-8").strip()
    if len(text) > 10_000:
        raise SystemExit(f"Dataset prompt is {len(text)} chars; the API limit is 10,000.")
    return text


def _invent(client, split: str, **extra):
    spec = SYNTHETIC_SPLITS[split]
    return client.datasets.invent(
        rows=spec.rows,
        name=spec.dataset_name,
        dataset_prompt=dataset_prompt(),
        training_type="instruction_dataset",
        **extra,
    )


def estimate(client, model_id: str) -> None:
    """Price every synthetic split and check the training model id. Free."""
    total, available = 0.0, 0.0
    for split, spec in SYNTHETIC_SPLITS.items():
        quote = _invent(client, split, estimate=True)
        if not quote.estimate:
            raise SystemExit("The server did not treat this as an estimate. Stopping.")
        print(f"{split:<16} {spec.rows:>5} rows  ->  {quote.estimated_credits:,.1f} credits")
        total += quote.estimated_credits
        available = quote.available_credits

    print(f"\nSynthetic data total: {total:,.1f} credits")
    print(f"Available now:        {available:,.1f} credits")
    print(f"Left after data:      {available - total:,.1f} credits")
    print(f"\nTraining model '{model_id}' available: {model_id in to_json(client.autoscientist.list_models())}")


def generate(client, state: State, split: str, confirmed: bool) -> None:
    """Start (or resume) generation of one split, wait, download, normalise."""
    key = f"dataset.{split}"
    dataset_id = state.get(key).get("id")
    if dataset_id:
        print(f"Resuming {split} dataset {dataset_id} (no new charge).")
    else:
        confirm_spend(confirmed, f"Generating {split}")
        job = _invent(client, split, idempotency_key=f"kavach-{split}-{JOB_VERSION}")
        dataset_id = job.id
        state.update(key, id=dataset_id)
        print(f"Started {split} dataset {dataset_id}")

    record = wait_for_dataset(client, dataset_id)
    state.update(key, status=record.status, rows=record.row_count)

    raw_path = DATA_DIR / "raw" / f"invent_{split}.jsonl"
    raw_path.parent.mkdir(parents=True, exist_ok=True)
    client.datasets.download(dataset_id, file_format="jsonl").write_to_file(raw_path)
    print(f"Downloaded {record.row_count} rows to {raw_path}")

    examples = load_examples(f"raw/invent_{split}")
    for ex in examples:
        ex.source = "synthetic"
    save_examples(split, examples)
