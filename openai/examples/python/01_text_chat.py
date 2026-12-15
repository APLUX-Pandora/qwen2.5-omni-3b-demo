"""Text generation and streaming with the OpenAI Python client. Start the server first: sh openai/start.sh"""
import os

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost"),
)
MODEL = "qwen2.5-omni-3b"
QUESTION = "请用一句话介绍你自己。"
STREAM_QUESTION = "用两句话说明端侧推理的优点。"

print("models:", [m.id for m in client.models.list()])
reply = client.chat.completions.create(
    model=MODEL,
    max_tokens=512,
    temperature=0.0,
    extra_body={"repetition_penalty": 1.0},
    messages=[{"role": "user", "content": QUESTION}],
)
print("Generate:", reply.choices[0].message.content)

stream = client.chat.completions.create(
    model=MODEL,
    max_tokens=256,
    temperature=0.0,
    extra_body={"repetition_penalty": 1.0},
    stream=True,
    messages=[{"role": "user", "content": STREAM_QUESTION}],
)
print("Stream: ", end="", flush=True)
for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
print()
