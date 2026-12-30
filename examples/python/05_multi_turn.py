"""Multi-turn KV cache reuse, context inspection, and explicit cache.reset()."""
from pathlib import Path

from pandora_qwen25_omni import DynamicCache, LanguageModel

MODEL_FILE = Path("models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu")
MMPROJ_FILE = Path("models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu")
QUESTIONS = ("我叫小秦。", "我叫什么？", "用英文回答上一题。")

with LanguageModel.from_pretrained(MODEL_FILE, mmproj_file=MMPROJ_FILE) as model, DynamicCache() as cache:
    for question in QUESTIONS:
        result = model.generate(
            [{"role": "user", "content": question}],
            past_key_values=cache,
            max_new_tokens=512,
            do_sample=False,
            repetition_penalty=1.0,
        )
        print("User:", question)
        print("Assistant:", result.text)
        if result.finish_reason != "stop":
            break

    info = cache.query()
    print(
        f"Context: turns={info['turns']} used={info['logical_history_tokens']} "
        f"system={info['system_tokens']} turn_tokens={list(info['turn_tokens'])} "
        f"remaining={info['remaining_tokens']}"
    )

    cache.reset()
    after = cache.query()
    print(f"After reset: turns={after['turns']} used={after['logical_history_tokens']} valid={after['valid']}")

    fresh = model.generate(
        [{"role": "user", "content": "用一句话说明 KV 缓存重置的作用。"}],
        past_key_values=cache,
        max_new_tokens=128,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print("After reset reply:", fresh.text)
