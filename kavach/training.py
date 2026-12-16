"""AutoScientist: launch one training run, follow it, download the checkpoint."""
import tarfile
import time
from pathlib import Path

from .api import State, confirm_spend, poll, to_json
from .config import BASE_MODEL, JOB_VERSION, MAX_ITERATIONS, MODEL_DIR, TARGET_WIN_RATE

TERMINAL = {"succeeded", "failed", "cancelled"}


def train(client, state: State, confirmed: bool) -> None:
    """Start (or resume) the single training run and wait for it."""
    dataset = state.get("dataset.train_combined")
    if dataset.get("status") != "succeeded":
        raise SystemExit("Training data is not uploaded yet. Run: python -m kavach upload")

    run_id = state.get("run").get("id")
    if run_id:
        print(f"Resuming run {run_id} (no new charge).")
    else:
        confirm_spend(confirmed, "Training")
        run = client.autoscientist.create(
            dataset_id=dataset["id"],
            model=BASE_MODEL,
            training_method="instruction",
            # Uploaded raw datasets keep the file columns under an "original_" prefix.
            column_mapping={"prompt": "original_prompt", "completion": "original_completion"},
            max_iterations=MAX_ITERATIONS,
            target_win_rate=TARGET_WIN_RATE,
            idempotency_key=f"kavach-run-{JOB_VERSION}",
        )
        run_id = run.id
        state.update("run", id=run_id, model=BASE_MODEL)
        print(f"Started run {run_id} on {BASE_MODEL}")

    run = wait_for_run(client, run_id)
    state.update("run", status=run.status, best_win_rate=run.best_win_rate)
    print(to_json(run))


def wait_for_run(client, run_id: str, poll_seconds: int = 60):
    while True:
        run = poll(lambda: client.autoscientist.get(run_id))
        print(
            f"[{time.strftime('%H:%M:%S')}] {run.status}  iteration "
            f"{run.iterations_completed}/{run.max_iterations}  best win rate {run.best_win_rate}",
            flush=True,
        )
        if run.status in TERMINAL:
            return run
        time.sleep(poll_seconds)


def download(client, state: State) -> Path:
    """Download and unpack the best checkpoint (a LoRA adapter). Free."""
    run_id = state.get("run").get("id")
    if not run_id:
        raise SystemExit("No training run recorded in state.json.")
    run = client.autoscientist.get(run_id)
    if not run.download_available:
        raise SystemExit(f"Checkpoint not available yet (run status: {run.status}).")

    MODEL_DIR.mkdir(exist_ok=True)
    archive = MODEL_DIR / "best-checkpoint.tgz"
    with client.autoscientist.with_streaming_response.download(run_id) as response:
        response.stream_to_file(archive)

    with tarfile.open(archive) as tar:
        tar.extractall(MODEL_DIR / "adapter", filter="data")
    print(f"Unpacked {archive.stat().st_size / 1e6:.1f} MB to {find_adapter_dir()}")
    return find_adapter_dir()


def find_adapter_dir() -> Path:
    """The folder inside the archive that holds adapter_config.json."""
    configs = list((MODEL_DIR / "adapter").rglob("adapter_config.json"))
    if not configs:
        raise SystemExit("No adapter found. Run: python -m kavach download")
    return configs[0].parent
