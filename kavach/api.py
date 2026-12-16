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
        # Re-read first: another kavach process may have recorded its own jobs meanwhile.
        if STATE_FILE.exists():
            on_disk = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            self._data = {**self._data, **on_disk}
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


def poll(fetch, *, retries: int = 20, pause: int = 30):
    """Call fetch(); ride out short network drops instead of crashing a long wait."""
    import time

    from adaption import APIConnectionError, APITimeoutError

    for attempt in range(retries):
        try:
            return fetch()
        except (APIConnectionError, APITimeoutError) as exc:
            print(f"  network error ({type(exc).__name__}); retrying in {pause}s [{attempt + 1}/{retries}]",
                  flush=True)
            time.sleep(pause)
    return fetch()


def wait_for_dataset(client, dataset_id: str, poll_seconds: int = 15):
    """Poll a dataset until it finishes; return the final record."""
    import time

    while True:
        record = poll(lambda: client.datasets.get(dataset_id))
        percent = record.progress.percent if record.progress else None
        print(f"[{time.strftime('%H:%M:%S')}] {record.status} {percent if percent is not None else ''}", flush=True)
        if record.status == "succeeded":
            return record
        if record.status == "failed":
            raise SystemExit(f"Dataset {dataset_id} failed: {to_json(record.error_data or {})}")
        time.sleep(poll_seconds)


def hosted_call(client, model: str, instructions: str, prompt: str, max_tokens: int = 300) -> str | None:
    """One Responses API call; waits out rate limits; None on other errors."""
    import time

    for attempt in range(4):
        try:
            response = client.responses.create(
                model=model, instructions=instructions, input=prompt,
                temperature=0, max_output_tokens=max_tokens,
            )
            return response.output_text
        except Exception as exc:
            if "rate limit" in str(exc).lower() and attempt < 3:
                time.sleep(65)  # the API asks for a 60 s pause
                continue
            print(f"  hosted call failed: {exc}")
            return None
    return None
