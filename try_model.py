"""Download Kavach from Hugging Face and test it on your own messages.

    python try_model.py                       # type messages one by one
    python try_model.py "message" "message"   # test the given messages
"""
import os
import sys

os.environ.setdefault("USE_HUB_KERNELS", "NO")  # Windows has no triton

import torch
from peft import PeftModel
from transformers import AutoModelForImageTextToText, AutoTokenizer, BitsAndBytesConfig

BASE = "Qwen/Qwen3.5-2B"
ADAPTER = "rajehsravi332/kavach-qwen3.5-2b-lora"

tokenizer = AutoTokenizer.from_pretrained(BASE)
# 4-bit fits a 4 GB GPU; on a bigger GPU you can use torch_dtype=torch.float16 instead.
quant = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_compute_dtype=torch.float16)
base = AutoModelForImageTextToText.from_pretrained(BASE, quantization_config=quant, device_map="cuda")
model = PeftModel.from_pretrained(base, ADAPTER).eval()


def analyze(message, channel="SMS", sender="unknown"):
    prompt = f"Analyze this message for scams.\nChannel: {channel}\nSender: {sender}\nMessage: {message}"
    text = tokenizer.apply_chat_template([{"role": "user", "content": prompt}], tokenize=False,
                                         add_generation_prompt=True, enable_thinking=False)
    inputs = tokenizer(text, return_tensors="pt").to("cuda")
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=160, do_sample=False)
    return tokenizer.decode(out[0, inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


if len(sys.argv) > 1:
    # python try_model.py "message one" "message two"
    for message in sys.argv[1:]:
        print(message, "\n ->", analyze(message), "\n")
else:
    # No message given: type messages one by one; empty line quits.
    print("\nType a message and press Enter (empty line to quit).")
    while message := input("\nMessage: ").strip():
        print(" ->", analyze(message))
