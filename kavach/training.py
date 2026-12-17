"""AutoScientist: launch one training run, follow it, download the checkpoint."""
import shutil
import tarfile
import time
from pathlib import Path

from .api import State, confirm_spend, poll, to_json
from .config import BASE_MODEL, MAX_ITERATIONS, MODEL_DIR, RUN_VERSION, TARGET_WIN_RATE, TRAIN_HYPERPARAMS

RUN_KEY = f"run.{RUN_VERSION}"  # state.json key of the current training run

TERMINAL = {"succeeded", "failed", "cancelled"}


def train(client, state: State, confirmed: bool) -> None:
    """Start (or resume) the single training run and wait for it."""
    dataset = state.get("dataset.train_combined")
    if dataset.get("status") != "succeeded":
        raise SystemExit("Training data is not uploaded yet. Run: python -m kavach upload")

    run_id = state.get(RUN_KEY).get("id")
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
            idempotency_key=f"kavach-run-{RUN_VERSION}",
            **_hyperparams(),
        )
        run_id = run.id
        state.update(RUN_KEY, id=run_id, model=BASE_MODEL)
        print(f"Started run {run_id} on {BASE_MODEL}")

    run = wait_for_run(client, run_id)
    state.update(RUN_KEY, status=run.status, best_win_rate=run.best_win_rate)
    print(to_json(run))


def _hyperparams() -> dict:
    overrides = TRAIN_HYPERPARAMS[RUN_VERSION]
    return {"hyperparams": overrides} if overrides else {}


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
    run_id = state.get(RUN_KEY).get("id")
    if not run_id:
        raise SystemExit(f"No training run {RUN_VERSION} recorded in state.json.")
    run = client.autoscientist.get(run_id)
    if not run.download_available:
        raise SystemExit(f"Checkpoint not available yet (run status: {run.status}).")

    MODEL_DIR.mkdir(exist_ok=True)
    archive = MODEL_DIR / "best-checkpoint.tgz"
    with client.autoscientist.with_streaming_response.download(run_id) as response:
        response.stream_to_file(archive)

    shutil.rmtree(MODEL_DIR / "adapter", ignore_errors=True)  # drop any older run's adapter
    _extract(archive, MODEL_DIR / "adapter")
    print(f"Unpacked {archive.stat().st_size / 1e6:.1f} MB to {find_adapter_dir()}")
    return find_adapter_dir()


def _extract(archive: Path, target: Path) -> None:
    """Unpack the checkpoint. AutoScientist serves zstd-compressed tars, which
    Python's tarfile only reads natively from 3.14, so stream through zstandard."""
    with archive.open("rb") as raw:
        is_zstd = raw.read(4) == b"\x28\xb5\x2f\xfd"
    if not is_zstd:
        with tarfile.open(archive) as tar:
            tar.extractall(target, filter="data")
        return
    import zstandard

    with archive.open("rb") as raw, zstandard.ZstdDecompressor().stream_reader(raw) as stream:
        with tarfile.open(fileobj=stream, mode="r|") as tar:
            tar.extractall(target, filter="data")


def find_adapter_dir() -> Path:
    """The folder inside the archive that holds adapter_config.json."""
    configs = list((MODEL_DIR / "adapter").rglob("adapter_config.json"))
    if not configs:
        raise SystemExit("No adapter found. Run: python -m kavach download")
    return configs[0].parent
