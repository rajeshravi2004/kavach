"""Adaption client creation and the local record of jobs we have paid for."""
import json
import os

from .config import ROOT, STATE_FILE


def _load_dotenv() -> None:
    env_file = ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def get_client():
    _load_dotenv()
    if not os.environ.get("ADAPTION_API_KEY"):
        raise SystemExit("ADAPTION_API_KEY is not set. Copy .env.example to .env and add your key.")
    from adaption import Adaption

    return Adaption()


class State:
    """Remembers dataset and run ids in state.json so no job is ever paid for twice."""

    def __init__(self) -> None:
        self._data = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}

    def get(self, key: str) -> dict:
        return self._data.get(key, {})

    def update(self, key: str, **values) -> None:
        self._data.setdefault(key, {}).update(values)
        STATE_FILE.write_text(json.dumps(self._data, indent=2), encoding="utf-8")

    def all(self) -> dict:
        return dict(self._data)


def to_json(obj) -> str:
    """Pretty-print an SDK response model."""
    if hasattr(obj, "model_dump"):
        obj = obj.model_dump(mode="json", exclude_none=True)
    return json.dumps(obj, indent=2, ensure_ascii=False)


def confirm_spend(confirmed: bool, what: str) -> None:
    if not confirmed:
        raise SystemExit(f"{what} spends credits. Re-run with --yes once you have checked the cost.")


def wait_for_dataset(client, dataset_id: str, poll_seconds: int = 15):
    """Poll a dataset until it finishes; return the final record."""
    import time

    while True:
        record = client.datasets.get(dataset_id)
        percent = record.progress.percent if record.progress else None
        print(f"[{time.strftime('%H:%M:%S')}] {record.status} {percent if percent is not None else ''}", flush=True)
        if record.status == "succeeded":
            return record
        if record.status == "failed":
            raise SystemExit(f"Dataset {dataset_id} failed: {to_json(record.error_data or {})}")
        time.sleep(poll_seconds)
