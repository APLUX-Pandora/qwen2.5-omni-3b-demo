"""Run concurrent streaming requests and isolated multi-turn caches on one loaded model."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pandora_qwen25_omni import DynamicCache, LanguageModel

MODEL_FILE = Path("models/targets/pnpu/Qwen2.5-Omni-3B-Q4_K_M.pnpu")
MMPROJ_FILE = Path("models/targets/pnpu/mmproj-Qwen2.5-Omni-3B-Q8_0.pnpu")
MAX_CONCURRENCY = 2
SESSIONS = (
    ("Session A", ("我叫小秦。", "我叫什么？")),
    ("Session B", ("我叫小王。", "我叫什么？")),
)


def run_session(model, label, turns):
    outputs = []
    with DynamicCache() as cache:
        for question in turns:
            chunks = []
            with model.generate_stream(
                [{"role": "user", "content": question}],
                past_key_values=cache,
                max_new_tokens=128,
                do_sample=False,
                repetition_penalty=1.0,
            ) as stream:
                for update in stream:
                    if update.delta:
                        chunks.append(update.delta)
            outputs.append((question, stream.result.text, len(chunks)))
    return label, outputs


with LanguageModel.from_pretrained(
    MODEL_FILE,
    mmproj_file=MMPROJ_FILE,
    max_concurrency=MAX_CONCURRENCY,
) as model:
    with ThreadPoolExecutor(max_workers=MAX_CONCURRENCY) as pool:
        futures = [pool.submit(run_session, model, label, turns) for label, turns in SESSIONS]
        for future in futures:
            label, outputs = future.result()
            print(f"=== {label} ===")
            for question, answer, chunk_count in outputs:
                print(f"User: {question}")
                print(f"Assistant ({chunk_count} chunks): {answer}")
