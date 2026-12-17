"""The systems we compare. Each one maps a batch of prompts to raw model texts.

- base:      the untrained base model, run locally, told the output format.
- finetuned: base model + our LoRA adapter, run locally, prompt only (as trained).
- hosted:    the large hosted model through the Adaption Responses API, told the format.
"""
import importlib.util
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from .api import hosted_call
from .config import BASE_MODEL, LARGE_MODEL
from .schema import ZERO_SHOT_INSTRUCTIONS

Predictor = Callable[[list[str]], list[str]]
SYSTEMS = ("base", "finetuned", "hosted")
LOCAL_BATCH_SIZE = 8
MAX_NEW_TOKENS = 160


def make_predictor(system: str, client=None) -> Predictor:
    if system == "hosted":
        return _hosted(client, LARGE_MODEL)
    if system == "base":
        return _local(adapter_dir=None, instructions=ZERO_SHOT_INSTRUCTIONS)
    if system == "finetuned":
        from .training import find_adapter_dir

        return _local(adapter_dir=find_adapter_dir(), instructions=None)
    raise ValueError(f"Unknown system '{system}'. Choose from {SYSTEMS}.")


# ---------------------------------------------------------------- hosted

def _hosted(client, model: str, workers: int = 4) -> Predictor:
    def one(prompt: str) -> str:
        # A failed call is scored as invalid output rather than crashing the run.
        return hosted_call(client, model, ZERO_SHOT_INSTRUCTIONS, prompt) or "ERROR"

    def predict(prompts: list[str]) -> list[str]:
        with ThreadPoolExecutor(workers) as pool:
            return list(pool.map(one, prompts))

    return predict


# ---------------------------------------------------------------- local

def _local(adapter_dir, instructions: str | None) -> Predictor:
    # Qwen3.5 asks transformers for a hub kernel ("fla") that needs triton, which
    # Windows lacks. Without triton, use the plain PyTorch implementation instead.
    if importlib.util.find_spec("triton") is None:
        os.environ.setdefault("USE_HUB_KERNELS", "NO")

    # Heavy imports only when a local model is actually used.
    import torch
    from transformers import AutoTokenizer

    device = "cuda" if torch.cuda.is_available() else "cpu"
    tokenizer_source = adapter_dir if adapter_dir and (adapter_dir / "tokenizer.json").exists() else BASE_MODEL
    tokenizer = AutoTokenizer.from_pretrained(tokenizer_source)
    tokenizer.padding_side = "left"  # decoder-only models must be left-padded for batching
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token

    # The adapter was trained on the full image+text model, whose layers sit under
    # model.language_model.*; load that same class so every adapter weight finds its layer.
    model = _load_base_model(_load_options(device), multimodal=adapter_dir is not None)
    if adapter_dir:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, str(adapter_dir))
        _check_adapter_loaded(model)
    model.eval()

    def to_text(prompt: str) -> str:
        messages = [{"role": "user", "content": prompt}]
        if instructions:
            messages.insert(0, {"role": "system", "content": instructions})
        try:  # Qwen chat templates accept enable_thinking; others raise TypeError.
            return tokenizer.apply_chat_template(
                messages, tokenize=False, add_generation_prompt=True, enable_thinking=False
            )
        except TypeError:
            return tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)

    def predict(prompts: list[str]) -> list[str]:
        outputs = []
        for start in range(0, len(prompts), LOCAL_BATCH_SIZE):
            batch = [to_text(p) for p in prompts[start:start + LOCAL_BATCH_SIZE]]
            inputs = tokenizer(batch, return_tensors="pt", padding=True).to(device)
            with torch.no_grad():
                generated = model.generate(
                    **inputs, max_new_tokens=MAX_NEW_TOKENS, do_sample=False,
                    pad_token_id=tokenizer.pad_token_id,
                )
            new_tokens = generated[:, inputs["input_ids"].shape[1]:]
            outputs += tokenizer.batch_decode(new_tokens, skip_special_tokens=True)
        return outputs

    return predict


def _load_base_model(options: dict, multimodal: bool = False):
    """Qwen3.5 checkpoints are image+text models; we only feed text. The text-only
    class is lighter, but a fine-tuned adapter needs the class it was trained on."""
    from transformers import AutoModelForCausalLM, AutoModelForImageTextToText

    if multimodal:
        return AutoModelForImageTextToText.from_pretrained(BASE_MODEL, **options)
    try:
        return AutoModelForCausalLM.from_pretrained(BASE_MODEL, **options)
    except ValueError:
        return AutoModelForImageTextToText.from_pretrained(BASE_MODEL, **options)


def _check_adapter_loaded(model) -> None:
    """PEFT only warns when adapter keys do not match the model's layers, leaving the
    LoRA weights at zero. Fail loudly instead of silently evaluating the base model."""
    lora_b = [p for name, p in model.named_parameters() if "lora_B" in name]
    if not lora_b or all(float(p.abs().sum()) == 0 for p in lora_b):
        raise SystemExit("Adapter weights did not load onto the model (layer names do not match).")


def _load_options(device: str) -> dict:
    """fp32 on CPU; fp16 on a big GPU; 4-bit on a small GPU (e.g. a 4 GB laptop card)."""
    import torch

    if device == "cpu":
        return {"torch_dtype": torch.float32}
    vram_gb = torch.cuda.get_device_properties(0).total_memory / 1e9
    if vram_gb >= 8:
        return {"torch_dtype": torch.float16, "device_map": "cuda"}
    from transformers import BitsAndBytesConfig

    quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16)
    return {"quantization_config": quant, "device_map": "cuda"}
