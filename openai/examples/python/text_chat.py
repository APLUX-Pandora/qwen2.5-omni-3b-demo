"""Stream a text reply with the OpenAI Python client. Start the server first: sh openai/start.sh"""
import os

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost"),
)
MODEL = "qwen2.5-omni-3b"
QUESTION = "请用一句话介绍你自己。"

print("models:", [m.id for m in client.models.list()])
stream = client.chat.completions.create(
    model=MODEL,
    max_tokens=512,
    stream=True,
    messages=[{"role": "user", "content": QUESTION}],
)
print("answer: ", end="", flush=True)
for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
print()
