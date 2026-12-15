"""Run concurrent streaming requests and isolated multi-turn caches on one loaded model."""
from concurrent.futures import ThreadPoolExecutor

from pandora_qwen25_omni import DynamicCache, LanguageModel

MODEL_DIR = "models"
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


with LanguageModel.from_pretrained(MODEL_DIR, max_concurrency=MAX_CONCURRENCY) as model:
    print("max_concurrency:", model.capabilities["max_concurrency"])
    with ThreadPoolExecutor(max_workers=len(SESSIONS)) as pool:
        futures = [pool.submit(run_session, model, label, turns) for label, turns in SESSIONS]
        for fut in futures:
            label, outputs = fut.result()
            for question, answer, n_chunks in outputs:
                print(f"[{label}] User: {question}")
                print(f"[{label}] Assistant ({n_chunks} chunks): {answer}")
