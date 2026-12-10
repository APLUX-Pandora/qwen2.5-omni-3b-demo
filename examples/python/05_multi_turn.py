"""Multi-turn KV cache reuse, context inspection, and explicit cache.reset()."""
from pandora_qwen25_omni import DynamicCache, LanguageModel

MODEL_DIR = "models"
QUESTIONS = ("我叫小秦。", "我叫什么？", "用英文回答上一题。")

with LanguageModel.from_pretrained(MODEL_DIR) as model, DynamicCache() as cache:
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
    reset_info = cache.query()
    print(
        f"After reset: turns={reset_info['turns']} "
        f"used={reset_info['logical_history_tokens']} "
        f"system={reset_info['system_tokens']} "
        f"turn_tokens={list(reset_info['turn_tokens'])}"
    )
    fresh = model.generate(
        [{"role": "user", "content": "我叫什么？"}],
        past_key_values=cache,
        max_new_tokens=128,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print("After reset answer:", fresh.text)
