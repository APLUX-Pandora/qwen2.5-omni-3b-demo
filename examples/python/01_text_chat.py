"""Text generation and streaming from the Demo root: python examples/python/01_text_chat.py."""
from pandora_qwen25_omni import LanguageModel

MODEL_DIR = "models"
QUESTION = "请用一句话介绍你自己。"
STREAM_QUESTION = "用两句话说明端侧推理的优点。"

with LanguageModel.from_pretrained(MODEL_DIR) as model:
    result = model.generate(
        [{"role": "user", "content": QUESTION}],
        max_new_tokens=512,
        do_sample=False,
        repetition_penalty=1.0,
    )
    print("Generate:", result.text)

    print("Stream: ", end="", flush=True)
    with model.generate_stream(
        [{"role": "user", "content": STREAM_QUESTION}],
        max_new_tokens=256,
        do_sample=False,
        repetition_penalty=1.0,
    ) as stream:
        for update in stream:
            if update.delta:
                print(update.delta, end="", flush=True)
    print()
