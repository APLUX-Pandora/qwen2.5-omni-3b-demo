"""Single-image and two-image questions via image_url data URLs. Start the server first: sh openai/start.sh"""
import base64
import os
from pathlib import Path

from openai import OpenAI

client = OpenAI(
    base_url=os.environ.get("OPENAI_BASE_URL", "http://localhost:7860/v1"),
    api_key=os.environ.get("OPENAI_API_KEY", "not-needed-on-localhost"),
)
MODEL = "qwen2.5-omni-3b"
ASSETS = Path(__file__).resolve().parents[3] / "examples" / "assets"
SYSTEM = (
    "You are Qwen, a virtual human developed by the Qwen Team, Alibaba Group, "
    "capable of perceiving auditory and visual inputs, as well as generating text and speech."
)


def image(name):
    data = base64.b64encode((ASSETS / name).read_bytes()).decode()
    return {"type": "image_url", "image_url": {"url": "data:image/png;base64," + data}}


single = client.chat.completions.create(
    model=MODEL,
    max_tokens=512,
    temperature=0.0,
    extra_body={"repetition_penalty": 1.0},
    messages=[
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": [
                image("first-red-square.png"),
                {"type": "text", "text": "请说出图片中图形的颜色和形状。"},
            ],
        },
    ],
)
print("Single image:", single.choices[0].message.content)

two = client.chat.completions.create(
    model=MODEL,
    max_tokens=512,
    temperature=0.0,
    extra_body={"repetition_penalty": 1.0},
    messages=[
        {"role": "system", "content": SYSTEM},
        {
            "role": "user",
            "content": [
                image("first-red-square.png"),
                image("second-blue-circle.png"),
                {"type": "text", "text": "请依次说出两张图片中图形的颜色和形状。"},
            ],
        },
    ],
)
print("Two images:", two.choices[0].message.content)
