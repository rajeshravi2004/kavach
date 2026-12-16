"""The systems we compare. Each one maps a batch of prompts to raw model texts.

- base:      the untrained base model, run locally, told the output format.
- finetuned: base model + our LoRA adapter, run locally, prompt only (as trained).
- hosted:    the large hosted model through the Adaption Responses API, told the format.
"""
import importlib.util
import os
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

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

def _hosted(client, model: str, workers: int = 8) -> Predictor:
    def one(prompt: str) -> str:
        try:
            response = client.responses.create(
                model=model,
                instructions=ZERO_SHOT_INSTRUCTIONS,
                input=prompt,
                temperature=0,
                max_output_tokens=300,
            )
            return response.output_text
        except Exception as exc:  # scored as invalid output rather than crashing the run
            return f"ERROR: {exc}"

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

    model = _load_base_model(_load_options(device))
    if adapter_dir:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, str(adapter_dir))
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


def _load_base_model(options: dict):
    """Qwen3.5 checkpoints are image+text models; we only feed text.
    Use the text-only class when transformers offers one, else the full model."""
    from transformers import AutoModelForCausalLM, AutoModelForImageTextToText

    try:
        return AutoModelForCausalLM.from_pretrained(BASE_MODEL, **options)
    except ValueError:
        return AutoModelForImageTextToText.from_pretrained(BASE_MODEL, **options)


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
