"""Send concurrent streaming requests across isolated conversations on one server.

Start the server with concurrency enabled first:
    sh openai/start.sh --no-web --max-concurrency 2
"""
import os
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI

BASE_URL = os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1")
API_KEY = os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost")
MODEL = "qwen2.5-omni-3b"
SESSIONS = (
    ("Session A", ("我叫小秦。", "我叫什么？")),
    ("Session B", ("我叫小王。", "我叫什么？")),
)


def run_conversation(label, turns):
    client = OpenAI(base_url=BASE_URL, api_key=API_KEY)
    conversation = client.conversations.create()
    outputs = []
    try:
        for question in turns:
            text_parts = []
            cached_tokens = 0
            stream = client.responses.create(
                model=MODEL,
                conversation=conversation.id,
                input=question,
                max_output_tokens=128,
                temperature=0.0,
                extra_body={"repetition_penalty": 1.0},
                stream=True,
            )
            for event in stream:
                if event.type == "response.output_text.delta":
                    text_parts.append(event.delta)
                elif event.type == "response.completed":
                    usage = getattr(event.response, "usage", None)
                    details = getattr(usage, "input_tokens_details", None)
                    cached_tokens = getattr(details, "cached_tokens", 0) or 0
            outputs.append((question, "".join(text_parts), cached_tokens))
    finally:
        client.conversations.delete(conversation.id)
    return label, outputs


with ThreadPoolExecutor(max_workers=len(SESSIONS)) as pool:
    futures = [pool.submit(run_conversation, label, turns) for label, turns in SESSIONS]
    for fut in futures:
        label, outputs = fut.result()
        for question, answer, cached in outputs:
            print(f"[{label}] User: {question}")
            print(f"[{label}] Assistant (cached={cached}): {answer}")
